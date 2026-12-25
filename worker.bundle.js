var __create = Object.create;
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __getProtoOf = Object.getPrototypeOf;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __name = (target, value) => __defProp(target, "name", { value, configurable: true });
var __commonJS = (cb, mod) => function __require() {
  try {
    return mod || (0, cb[__getOwnPropNames(cb)[0]])((mod = { exports: {} }).exports, mod), mod.exports;
  } catch (e) {
    throw mod = 0, e;
  }
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toESM = (mod, isNodeMode, target) => (target = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(
  // If the importer is in node compatibility mode or this is not an ESM
  // file that has been converted to a CommonJS file using a Babel-
  // compatible transform (i.e. "__esModule" has not been set), then set
  // "default" to the CommonJS "module.exports" for node compatibility.
  isNodeMode || !mod || !mod.__esModule ? __defProp(target, "default", { value: mod, enumerable: true }) : target,
  mod
));

// ../shared/core.js
var require_core = __commonJS({
  "../shared/core.js"(exports, module) {
    function normalizeConfig2(cfg) {
      if (!Array.isArray(cfg.sources)) cfg.sources = [];
      if (cfg.originUrl && cfg.sources.length === 0) {
        cfg.sources.push({
          id: "default",
          name: cfg.name || "\u9ED8\u8BA4\u6E90",
          originUrl: cfg.originUrl,
          defaultRatio: cfg.defaultRatio == null ? 1.33 : cfg.defaultRatio,
          ratioByKey: cfg.ratioByKey || {},
          ratioByName: cfg.ratioByName || []
        });
        delete cfg.originUrl;
        delete cfg.defaultRatio;
        delete cfg.ratioByKey;
        delete cfg.ratioByName;
        delete cfg.name;
      }
      cfg.sources.forEach((s) => {
        if (!s.id) s.id = "src_" + Math.random().toString(36).slice(2, 8);
        if (!s.name) s.name = "\u672A\u547D\u540D\u6E90";
        if (!s.originUrl) s.originUrl = "";
        if (s.defaultRatio == null) s.defaultRatio = 1.33;
        if (!s.ratioByKey || typeof s.ratioByKey !== "object") s.ratioByKey = {};
        if (!Array.isArray(s.ratioByName)) s.ratioByName = [];
        if (!Array.isArray(s.deletedKeys)) s.deletedKeys = [];
        if (!Array.isArray(s.siteOrder)) s.siteOrder = [];
        if (s.pySite && typeof s.pySite === "object") {
          if (!s.pySite.fileName) s.pySite = null;
          else if (!s.pySite.sourceId) s.pySite.sourceId = s.id;
        }
      });
      if (!cfg.styleType) cfg.styleType = "rect";
      return cfg;
    }
    __name(normalizeConfig2, "normalizeConfig");
    function findSource2(cfg, id) {
      return id ? cfg.sources.find((s) => s.id === id) : null;
    }
    __name(findSource2, "findSource");
    function getSource2(cfg, id) {
      if (!id) return cfg.sources[0];
      return cfg.sources.find((s) => s.id === id) || cfg.sources[0];
    }
    __name(getSource2, "getSource");
    function ratioInfo(site, src) {
      if (site.key && Object.prototype.hasOwnProperty.call(src.ratioByKey || {}, site.key)) {
        return { ratio: src.ratioByKey[site.key], source: "key" };
      }
      if (site.name) {
        for (const rule of src.ratioByName || []) {
          if (String(site.name).includes(rule.contains)) return { ratio: rule.ratio, source: "name" };
        }
      }
      if (site.style && typeof site.style.ratio === "number") {
        return { ratio: site.style.ratio, source: "style" };
      }
      return { ratio: src.defaultRatio == null ? 1.33 : src.defaultRatio, source: "default" };
    }
    __name(ratioInfo, "ratioInfo");
    function applyStyle(site, src, styleType) {
      if (site && typeof site === "object") {
        site.style = { type: styleType || "rect", ratio: ratioInfo(site, src).ratio };
      }
    }
    __name(applyStyle, "applyStyle");
    function siteId2(site) {
      if (!site || typeof site !== "object") return "";
      if (site.key != null && String(site.key).trim()) return "key:" + String(site.key);
      if (site.name != null && String(site.name).trim()) return "name:" + String(site.name);
      if (site.api != null && String(site.api).trim()) return "api:" + String(site.api);
      return "";
    }
    __name(siteId2, "siteId");
    function getSitesArray2(data) {
      if (!data || typeof data !== "object") return null;
      if (Array.isArray(data.sites)) return data.sites;
      const isSiteArray = /* @__PURE__ */ __name((node) => Array.isArray(node) && node.some((s) => s && typeof s === "object" && typeof s.api === "string"), "isSiteArray");
      if (isSiteArray(data)) return data;
      let found = null;
      const walk = /* @__PURE__ */ __name((node) => {
        if (found) return;
        if (Array.isArray(node)) {
          if (isSiteArray(node)) found = node;
          else node.forEach(walk);
        } else if (node && typeof node === "object") {
          Object.values(node).forEach(walk);
        }
      }, "walk");
      walk(data);
      return found;
    }
    __name(getSitesArray2, "getSitesArray");
    function allSites(data) {
      return getSitesArray2(data) || [];
    }
    __name(allSites, "allSites");
    function safeDecode2(s) {
      try {
        return decodeURIComponent(s || "");
      } catch (_) {
        return String(s || "");
      }
    }
    __name(safeDecode2, "safeDecode");
    function safeSegment2(s) {
      return String(s || "").replace(/[^A-Za-z0-9_-]/g, "_").slice(0, 64) || "default";
    }
    __name(safeSegment2, "safeSegment");
    function safeFileName2(name) {
      const base = String(name || "").replace(/\\/g, "/").split("/").pop() || "";
      const cleaned = base.replace(/[^A-Za-z0-9._\-\u4e00-\u9fa5]/g, "_").slice(0, 80);
      const stem = cleaned.replace(/\.py$/i, "").replace(/\._+$/, "") || "script";
      return stem + ".py";
    }
    __name(safeFileName2, "safeFileName");
    function scriptKey(sourceId, fileName) {
      return safeSegment2(sourceId) + "/" + safeFileName2(fileName);
    }
    __name(scriptKey, "scriptKey");
    function baseUrl2(req) {
      const headers = req && req.headers || {};
      const url = req && req.url ? new URL(req.url, "http://localhost") : null;
      const proto = String(headers["x-forwarded-proto"] || "").split(",")[0].trim() || (url ? url.protocol.replace(":", "") : "http");
      const host = String(headers["x-forwarded-host"] || headers.host || "").split(",")[0].trim() || (url && url.host !== "localhost" ? url.host : "");
      return proto + "://" + (host || "localhost:" + (req && req.port || 3e3));
    }
    __name(baseUrl2, "baseUrl");
    function pySiteApi2(py, base) {
      return base + "/py/" + encodeURIComponent(safeSegment2(py.sourceId || "")) + "/" + encodeURIComponent(safeFileName2(py.fileName));
    }
    __name(pySiteApi2, "pySiteApi");
    function publicPySite2(py, base) {
      if (!py || !py.fileName) return null;
      return {
        name: py.name || "",
        key: py.key || "",
        fileName: safeFileName2(py.fileName),
        url: pySiteApi2(py, base)
      };
    }
    __name(publicPySite2, "publicPySite");
    function buildPySite2(py, base) {
      const fileName = safeFileName2(py.fileName);
      const stem = fileName.replace(/\.py$/i, "");
      return {
        key: py.key || "py_" + stem,
        name: py.name || stem,
        type: 3,
        api: pySiteApi2(py, base),
        searchable: py.searchable == null ? 1 : Number(py.searchable),
        quickSearch: py.quickSearch == null ? 1 : Number(py.quickSearch),
        filterable: py.filterable == null ? 1 : Number(py.filterable)
      };
    }
    __name(buildPySite2, "buildPySite");
    function sortSites(list, order) {
      if (!Array.isArray(order) || !order.length) return list;
      const rank = /* @__PURE__ */ new Map();
      order.forEach((id, i) => {
        if (!rank.has(id)) rank.set(id, i);
      });
      return list.map((site, idx) => ({ site, idx })).sort((a, b) => {
        const ra = rank.has(siteId2(a.site)) ? rank.get(siteId2(a.site)) : Infinity;
        const rb = rank.has(siteId2(b.site)) ? rank.get(siteId2(b.site)) : Infinity;
        return ra !== rb ? ra - rb : a.idx - b.idx;
      }).map((x) => x.site);
    }
    __name(sortSites, "sortSites");
    function applySiteChanges2(data, src, base) {
      const arr = getSitesArray2(data);
      if (!arr) return [];
      const deleted = new Set(src.deletedKeys || []);
      const list = arr.filter((s) => !deleted.has(siteId2(s)));
      if (src.pySite && src.pySite.fileName) list.unshift(buildPySite2(src.pySite, base));
      const ordered = sortSites(list, src.siteOrder);
      arr.length = 0;
      arr.push(...ordered);
      return arr;
    }
    __name(applySiteChanges2, "applySiteChanges");
    function injectStyle2(data, src, styleType, base) {
      const sites = applySiteChanges2(data, src, base);
      sites.forEach((s) => applyStyle(s, src, styleType));
      return data;
    }
    __name(injectStyle2, "injectStyle");
    function siteView2(site, src, isPy) {
      return {
        id: siteId2(site),
        key: site.key || "",
        name: site.name || "",
        api: site.api || "",
        isPy: !!isPy,
        ...ratioInfo(site, src)
      };
    }
    __name(siteView2, "siteView");
    function cleanRatioMap2(obj) {
      const clean = {};
      if (obj && typeof obj === "object" && !Array.isArray(obj)) {
        for (const k of Object.keys(obj)) {
          const v = Number(obj[k]);
          if (!isNaN(v)) clean[k] = v;
        }
      }
      return clean;
    }
    __name(cleanRatioMap2, "cleanRatioMap");
    function publicSource2(s) {
      return { id: s.id, name: s.name, originUrl: s.originUrl, defaultRatio: s.defaultRatio };
    }
    __name(publicSource2, "publicSource");
    module.exports = {
      normalizeConfig: normalizeConfig2,
      findSource: findSource2,
      getSource: getSource2,
      ratioInfo,
      applyStyle,
      siteId: siteId2,
      getSitesArray: getSitesArray2,
      allSites,
      safeDecode: safeDecode2,
      safeSegment: safeSegment2,
      safeFileName: safeFileName2,
      scriptKey,
      baseUrl: baseUrl2,
      pySiteApi: pySiteApi2,
      publicPySite: publicPySite2,
      buildPySite: buildPySite2,
      sortSites,
      applySiteChanges: applySiteChanges2,
      injectStyle: injectStyle2,
      siteView: siteView2,
      cleanRatioMap: cleanRatioMap2,
      publicSource: publicSource2
    };
  }
});

// ../shared/admin-html.js
var require_admin_html = __commonJS({
  "../shared/admin-html.js"(exports, module) {
    var ADMIN_HTML2 = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>JSON\u5F71\u89C6\u6E90WEB\u7BA1\u7406\u7CFB\u7EDF</title>
<style>
  * { box-sizing: border-box; }
  body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",sans-serif; background:#f5f6f8; color:#1f2733; }
  .wrap { max-width:1180px; margin:28px auto; padding:0 18px; }
  h1 { font-size:22px; margin:0 0 4px; }
  .sub { color:#7a8699; font-size:13px; margin:0 0 18px; }
  .card { background:#fff; border-radius:12px; padding:18px 20px; box-shadow:0 1px 4px rgba(0,0,0,.06); margin-bottom:16px; }
  .toolbar { display:flex; gap:12px; align-items:center; flex-wrap:wrap; }
  label { font-size:14px; color:#4a5568; }
  select, input[type=text], input[type=number] { padding:7px 9px; border:1px solid #cbd5e0; border-radius:7px; font-size:14px; background:#fff; }
  input[type=text] { width:260px; }
  input[type=file] { font-size:13px; padding:5px; border:1px dashed #cbd5e0; border-radius:7px; background:#fafcff; }
  button { padding:8px 15px; border:0; border-radius:7px; font-size:14px; cursor:pointer; background:#edf2f7; color:#2d3748; }
  button:hover { filter:brightness(.96); }
  button.primary { background:#3182ce; color:#fff; }
  button.bulk { background:#ebf4ff; color:#2b6cb0; }
  button.danger { background:#fff5f5; color:#c53030; }
  button.mini { padding:4px 10px; font-size:12px; }
  button.move-btn { padding:3px 7px; font-size:13px; background:#edf2f7; color:#4a5568; margin-right:4px; }
  button.move-btn:disabled { opacity:.35; cursor:not-allowed; }
  .tabs { display:flex; gap:8px; flex-wrap:wrap; align-items:center; }
  .tab { padding:7px 14px; border-radius:18px; background:#edf2f7; color:#4a5568; font-size:14px; cursor:pointer; }
  .tab.active { background:#3182ce; color:#fff; }
  .status { font-size:13px; color:#2f855a; min-height:18px; }
  .status.err { color:#c53030; }
  table { width:100%; border-collapse:collapse; }
  th, td { text-align:left; padding:10px 8px; border-bottom:1px solid #edf2f7; font-size:14px; vertical-align:middle; }
  th { color:#718096; font-weight:600; font-size:13px; }
  .muted { color:#a0aec0; font-size:13px; }
  .tag { display:inline-block; padding:2px 8px; border-radius:10px; font-size:12px; background:#f7fafc; color:#718096; }
  .tag.key { background:#ebf4ff; color:#2b6cb0; }
  .tag.name { background:#faf5ff; color:#6b46c1; }
  .tag.py { background:#f0fff4; color:#276749; }
  .custom-input { width:80px; margin-left:6px; }
  .actions { display:flex; gap:8px; flex-wrap:wrap; margin-top:14px; align-items:center; }
  .note { font-size:12px; color:#a0aec0; line-height:1.7; margin-top:10px; }
  .suburl { font-family:monospace; background:#f7fafc; padding:3px 8px; border-radius:6px; color:#2b6cb0; }
  #addForm { display:none; margin-top:12px; padding-top:12px; border-top:1px dashed #e2e8f0; }
  .py-box { margin-top:14px; padding:14px 16px; border:1px solid #c6f6d5; border-radius:10px; background:#f7fff9; }
  .py-head { display:flex; align-items:baseline; gap:10px; flex-wrap:wrap; margin-bottom:10px; font-size:14px; }
  .py-form { display:flex; gap:10px; align-items:center; flex-wrap:wrap; }
  .py-form input[type=text] { width:170px; }
  .py-current { margin-top:10px; font-size:13px; color:#276749; display:none; }
  .py-current a { color:#2b6cb0; }
  .deleted-box { margin-top:16px; padding-top:12px; border-top:1px dashed #e2e8f0; }
  .deleted-head { display:flex; gap:10px; align-items:center; margin-bottom:8px; font-size:13px; color:#718096; }
  .deleted-list { display:flex; gap:8px; flex-wrap:wrap; }
  .deleted-chip { display:inline-flex; gap:8px; align-items:center; background:#fff5f5; border:1px solid #fed7d7; border-radius:16px; padding:4px 8px 4px 12px; font-size:12px; color:#9b2c2c; }
</style>
</head>
<body>
<div class="wrap">
  <h1>JSON\u5F71\u89C6\u6E90WEB\u7BA1\u7406\u7CFB\u7EDF</h1>
  <p class="sub">\u591A\u6E90\u7BA1\u7406\uFF1A\u8BBE\u7F6E\u5404\u7AD9\u70B9\u6D77\u62A5\u6BD4\u4F8B\u3001\u4E0A\u4F20\u672C\u5730 PY \u811A\u672C\u7F6E\u9876\u6CE8\u5165\u3001\u5220\u9664/\u6062\u590D\u539F\u59CB JSON \u7AD9\u70B9\uFF0C\u4FDD\u5B58\u540E\u7ACB\u5373\u751F\u6548</p>

  <div class="card">
    <div class="tabs" id="tabs"></div>
    <div class="toolbar" style="margin-top:12px">
      <button id="addBtn">+ \u65B0\u589E\u6E90</button>
      <span class="status" id="status"></span>
    </div>
    <div id="addForm">
      <label>\u6E90\u540D\u79F0 <input type="text" id="newName" placeholder="\u4F8B\u5982\uFF1A\u6211\u7684MV\u6E90"></label>
      <label>\u8BA2\u9605\u5730\u5740 <input type="text" id="newUrl" placeholder="OmniBox \u8BA2\u9605\u94FE\u63A5"></label>
      <button class="primary" id="addConfirm">\u6DFB\u52A0</button>
      <button id="addCancel">\u53D6\u6D88</button>
    </div>
  </div>

  <div class="card" id="detail" style="display:none">
    <div class="toolbar">
      <label>\u6E90\u540D\u79F0 <input type="text" id="srcName"></label>
      <label>\u8BA2\u9605\u5730\u5740 <input type="text" id="srcUrl" placeholder="OmniBox \u8BA2\u9605\u94FE\u63A5"></label>
      <label>\u9ED8\u8BA4\u6BD4\u4F8B
        <select id="defaultRatio">
          <option value="0.75">\u7AD6\u7248 3:4</option>
          <option value="1">\u6B63\u65B9 1:1</option>
          <option value="1.33">\u6A2A\u7248 4:3</option>
          <option value="1.597">\u5BBD\u5C4F 16:10</option>
          <option value="1.78">\u5BBD\u5C4F 16:9</option>
          <option value="custom">\u81EA\u5B9A\u4E49\u2026</option>
        </select>
      </label>
      <input type="number" id="defaultCustom" class="custom-input" step="0.001" style="display:none" placeholder="\u6BD4\u4F8B\u503C">
    </div>
    <p class="note" id="subUrlLine"></p>

    <div class="py-box">
      <div class="py-head">
        <strong>\u672C\u5730 PY \u811A\u672C\u6CE8\u5165\uFF08\u7F6E\u9876\uFF09</strong>
        <span class="muted">\u4E0A\u4F20\u5230\u5F53\u524D\u6E90\u5E76\u6258\u7BA1\uFF0C\u81EA\u52A8\u751F\u6210 type:3 \u7AD9\u70B9\u63D2\u5165 sites[0]</span>
      </div>
      <div class="py-form">
        <input type="file" id="pyFile" accept=".py">
        <label>\u7AD9\u70B9\u540D\u79F0 <input type="text" id="pyName" placeholder="\u7559\u7A7A\u53D6\u6587\u4EF6\u540D"></label>
        <label>\u7AD9\u70B9 KEY <input type="text" id="pyKey" placeholder="\u7559\u7A7A\u81EA\u52A8\u751F\u6210"></label>
        <button class="primary" id="pyUploadBtn">\u4E0A\u4F20\u5E76\u7F6E\u9876</button>
        <button class="danger" id="pyRemoveBtn" style="display:none">\u79FB\u9664 PY \u7AD9\u70B9</button>
      </div>
      <div class="py-current" id="pyCurrent"></div>
    </div>

    <table style="margin-top:14px">
      <thead>
        <tr><th style="width:21%">\u7AD9\u70B9</th><th style="width:18%">KEY</th><th style="width:29%">\u6D77\u62A5\u6BD4\u4F8B</th><th style="width:11%">\u5F53\u524D\u6765\u6E90</th><th style="width:11%">\u6392\u5E8F</th><th style="width:10%">\u64CD\u4F5C</th></tr>
      </thead>
      <tbody id="rows"></tbody>
    </table>
    <div class="actions">
      <button class="bulk" data-bulk="1.33">\u5168\u90E8\u6A2A\u7248 4:3</button>
      <button class="bulk" data-bulk="0.75">\u5168\u90E8\u7AD6\u7248 3:4</button>
      <button class="bulk" data-bulk="follow">\u5168\u90E8\u8DDF\u968F\u9ED8\u8BA4</button>
      <button class="bulk" id="resetOrderBtn">\u6062\u590D\u9ED8\u8BA4\u6392\u5E8F</button>
      <button class="primary" id="saveBtn" style="margin-left:auto">\u4FDD\u5B58\u8BBE\u7F6E</button>
      <button class="danger" id="deleteBtn">\u5220\u9664\u6B64\u6E90</button>
    </div>
    <div class="deleted-box" id="deletedBox" style="display:none">
      <div class="deleted-head">
        <span id="deletedTitle"></span>
        <button class="bulk mini" id="restoreAllBtn">\u5168\u90E8\u6062\u590D</button>
      </div>
      <div class="deleted-list" id="deletedList"></div>
    </div>
    <p class="note">
      \u6765\u6E90\uFF1A<span class="tag key">\u5355\u72EC\u8BBE\u7F6E</span> \u8BE5\u7AD9\u70B9\u5DF2\u5355\u72EC\u6307\u5B9A \xB7
      <span class="tag name">\u540D\u79F0\u89C4\u5219</span> \u7531 config.json \u7684 ratioByName \u5339\u914D \xB7
      <span class="tag py">PY \u6CE8\u5165</span> \u7531\u672C\u5730\u811A\u672C\u7F6E\u9876\u6CE8\u5165 \xB7
      <span class="tag">\u9ED8\u8BA4</span> \u4F7F\u7528\u9ED8\u8BA4\u6BD4\u4F8B\u3002\u201C\u8DDF\u968F\u9ED8\u8BA4/\u89C4\u5219\u201D\u8868\u793A\u79FB\u9664\u8BE5\u7AD9\u70B9\u7684\u5355\u72EC\u8BBE\u7F6E\u3002
    </p>
  </div>
</div>

<script>
(function () {
  var PRESETS = [
    { v: '0.75', t: '\u7AD6\u7248 3:4' }, { v: '1', t: '\u6B63\u65B9 1:1' },
    { v: '1.33', t: '\u6A2A\u7248 4:3' }, { v: '1.597', t: '\u5BBD\u5C4F 16:10' }, { v: '1.78', t: '\u5BBD\u5C4F 16:9' }
  ];
  var SOURCE_LABEL = { key: '\u5355\u72EC\u8BBE\u7F6E', name: '\u540D\u79F0\u89C4\u5219', style: '\u539F\u6709style', default: '\u9ED8\u8BA4' };
  var $ = function (id) { return document.getElementById(id); };
  var sources = [];
  var activeId = null;

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function status(msg, isErr) {
    var el = $('status'); el.textContent = msg; el.className = 'status' + (isErr ? ' err' : '');
  }
  function matchPreset(ratio) {
    for (var i = 0; i < PRESETS.length; i++) {
      if (Math.abs(parseFloat(PRESETS[i].v) - ratio) < 0.0001) return PRESETS[i].v;
    }
    return null;
  }
  function activeSource() { return sources.find(function (s) { return s.id === activeId; }); }

  function renderTabs() {
    var box = $('tabs'); box.innerHTML = '';
    sources.forEach(function (s) {
      var el = document.createElement('div');
      el.className = 'tab' + (s.id === activeId ? ' active' : '');
      el.textContent = s.name;
      (function (id) { el.addEventListener('click', function () { selectSource(id); }); })(s.id);
      box.appendChild(el);
    });
  }

  function makeRatioSelect(site) {
    var td = document.createElement('td');
    if (!site.key) { td.textContent = '\uFF08\u65E0 key\uFF0C\u8BF7\u7528\u540D\u79F0\u89C4\u5219\uFF09'; td.className = 'muted'; return td; }
    var sel = document.createElement('select'); sel.className = 'ratio-select';
    sel.dataset.key = site.key;
    var follow = document.createElement('option'); follow.value = 'follow'; follow.textContent = '\u8DDF\u968F\u9ED8\u8BA4/\u89C4\u5219'; sel.appendChild(follow);
    PRESETS.forEach(function (p) {
      var o = document.createElement('option'); o.value = p.v; o.textContent = p.t; sel.appendChild(o);
    });
    var custom = document.createElement('option'); custom.value = 'custom'; custom.textContent = '\u81EA\u5B9A\u4E49\u2026'; sel.appendChild(custom);
    var preset = matchPreset(site.ratio);
    sel.value = site.source === 'key' ? (preset || 'custom') : 'follow';
    var input = document.createElement('input');
    input.type = 'number'; input.step = '0.001'; input.className = 'custom-input';
    input.value = site.ratio; input.style.display = sel.value === 'custom' ? 'inline-block' : 'none';
    sel.addEventListener('change', function () { input.style.display = sel.value === 'custom' ? 'inline-block' : 'none'; });
    td.appendChild(sel); td.appendChild(input);
    return td;
  }

  function renderPy(py) {
    var cur = $('pyCurrent');
    if (!py) {
      cur.style.display = 'none';
      $('pyRemoveBtn').style.display = 'none';
      return;
    }
    cur.style.display = 'block';
    $('pyRemoveBtn').style.display = 'inline-block';
    cur.innerHTML = '\u5F53\u524D PY \u7AD9\u70B9\uFF1A<strong>' + esc(py.name || py.fileName) + '</strong> \xB7 KEY <code>' +
      esc(py.key) + '</code> \xB7 \u811A\u672C <a href="' + esc(py.url) + '" target="_blank">' + esc(py.fileName) + '</a>';
  }

  function renderDeleted(keys) {
    var box = $('deletedBox');
    if (!keys || !keys.length) { box.style.display = 'none'; return; }
    box.style.display = 'block';
    $('deletedTitle').textContent = '\u5DF2\u5220\u9664\u7AD9\u70B9\uFF08' + keys.length + '\uFF0C\u53EF\u6062\u590D\uFF09\uFF1A';
    var list = $('deletedList'); list.innerHTML = '';
    keys.forEach(function (k) {
      var chip = document.createElement('span'); chip.className = 'deleted-chip';
      var label = document.createElement('span'); label.textContent = k; chip.appendChild(label);
      var btn = document.createElement('button'); btn.className = 'mini'; btn.textContent = '\u6062\u590D';
      (function (id) { btn.addEventListener('click', function () { changeSiteDeleted(id, false); }); })(k);
      chip.appendChild(btn); list.appendChild(chip);
    });
  }

  function renderSites(data) {
    var tbody = $('rows'); tbody.innerHTML = '';
    $('srcName').value = data.name || '';
    $('srcUrl').value = data.originUrl || '';
    var dp = matchPreset(data.defaultRatio);
    $('defaultRatio').value = dp || 'custom';
    $('defaultCustom').style.display = dp ? 'none' : 'inline-block';
    if (!dp) $('defaultCustom').value = data.defaultRatio;
    $('subUrlLine').innerHTML = '\u6B64\u6E90\u8BA2\u9605\u5730\u5740\uFF1A<span class="suburl">' + esc(location.protocol + '//' + location.host + '/s/' + data.id) + '</span>';
    renderPy(data.pySite);
    renderDeleted(data.deletedKeys);
    data.sites.forEach(function (site, idx) {
      var tr = document.createElement('tr');
      tr.dataset.siteId = site.id;
      var tdName = document.createElement('td'); tdName.textContent = site.name || '(\u672A\u547D\u540D)'; tr.appendChild(tdName);
      var tdKey = document.createElement('td'); tdKey.textContent = site.key || '-'; tdKey.className = 'muted'; tr.appendChild(tdKey);
      tr.appendChild(makeRatioSelect(site));
      var tdSrc = document.createElement('td');
      var tag = document.createElement('span');
      tag.className = 'tag' + (site.isPy ? ' py' : site.source === 'key' ? ' key' : site.source === 'name' ? ' name' : '');
      tag.textContent = site.isPy ? 'PY \u6CE8\u5165' : (SOURCE_LABEL[site.source] || site.source);
      tdSrc.appendChild(tag); tr.appendChild(tdSrc);
      var tdOrder = document.createElement('td');
      var up = document.createElement('button'); up.className = 'move-btn'; up.textContent = '\u2191'; up.title = '\u4E0A\u79FB';
      up.disabled = idx === 0;
      up.addEventListener('click', function () { moveSite(idx, -1); });
      var down = document.createElement('button'); down.className = 'move-btn'; down.textContent = '\u2193'; down.title = '\u4E0B\u79FB';
      down.disabled = idx === data.sites.length - 1;
      down.addEventListener('click', function () { moveSite(idx, 1); });
      tdOrder.appendChild(up); tdOrder.appendChild(down); tr.appendChild(tdOrder);
      var tdOp = document.createElement('td');
      var btn = document.createElement('button'); btn.className = 'danger mini';
      if (site.isPy) {
        btn.textContent = '\u79FB\u9664';
        btn.addEventListener('click', removePy);
      } else {
        btn.textContent = '\u5220\u9664';
        (function (id) { btn.addEventListener('click', function () { changeSiteDeleted(id, true); }); })(site.id);
      }
      tdOp.appendChild(btn); tr.appendChild(tdOp);
      tbody.appendChild(tr);
    });
    $('detail').style.display = '';
    status('\u5DF2\u52A0\u8F7D ' + data.sites.length + ' \u4E2A\u7AD9\u70B9');
  }

  async function loadSources() {
    try {
      var r = await fetch('/api/sources');
      var data = await r.json();
      if (!r.ok || data.error) throw new Error(data.error || ('HTTP ' + r.status));
      sources = data.sources;
      if (!activeId || !sources.some(function (s) { return s.id === activeId; })) {
        activeId = sources.length ? sources[0].id : null;
      }
      renderTabs();
      if (activeId) await selectSource(activeId);
      else { $('detail').style.display = 'none'; status('\u8FD8\u6CA1\u6709\u6E90\uFF0C\u70B9\u201C\u65B0\u589E\u6E90\u201D\u5F00\u59CB'); }
    } catch (e) { status('\u52A0\u8F7D\u5931\u8D25\uFF1A' + e.message, true); }
  }

  async function selectSource(id) {
    activeId = id; renderTabs(); status('\u52A0\u8F7D\u7AD9\u70B9\u4E2D\u2026');
    try {
      var r = await fetch('/api/sites?source=' + encodeURIComponent(id));
      var data = await r.json();
      if (!r.ok || data.error) throw new Error(data.error || ('HTTP ' + r.status));
      renderSites(data);
    } catch (e) { status('\u52A0\u8F7D\u7AD9\u70B9\u5931\u8D25\uFF1A' + e.message, true); }
  }

  function collect() {
    var map = {};
    document.querySelectorAll('.ratio-select').forEach(function (sel) {
      var k = sel.dataset.key;
      if (!k || sel.value === 'follow') return;
      var v = sel.value === 'custom' ? parseFloat(sel.nextElementSibling.value) : parseFloat(sel.value);
      if (!isNaN(v)) map[k] = v;
    });
    return map;
  }

  async function save() {
    var src = activeSource(); if (!src) return;
    var dv = $('defaultRatio').value;
    var defaultRatio = dv === 'custom' ? parseFloat($('defaultCustom').value) : parseFloat(dv);
    if (isNaN(defaultRatio)) { status('\u9ED8\u8BA4\u6BD4\u4F8B\u4E0D\u662F\u6709\u6548\u6570\u5B57', true); return; }
    var payload = {
      id: src.id,
      name: $('srcName').value.trim() || src.name,
      originUrl: $('srcUrl').value.trim(),
      defaultRatio: defaultRatio,
      ratioByKey: collect()
    };
    status('\u4FDD\u5B58\u4E2D\u2026');
    try {
      var r = await fetch('/api/sources', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
      });
      var res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || ('HTTP ' + r.status));
      sources = res.sources; renderTabs();
      status('\u4FDD\u5B58\u6210\u529F\uFF0C\u5DF2\u7ACB\u5373\u751F\u6548\uFF08' + Object.keys(payload.ratioByKey).length + ' \u4E2A\u7AD9\u70B9\u5355\u72EC\u8BBE\u7F6E\uFF09');
    } catch (e) { status('\u4FDD\u5B58\u5931\u8D25\uFF1A' + e.message, true); }
  }

  async function addSource() {
    var name = $('newName').value.trim();
    var url = $('newUrl').value.trim();
    if (!name) { status('\u8BF7\u586B\u6E90\u540D\u79F0', true); return; }
    status('\u6DFB\u52A0\u4E2D\u2026');
    try {
      var r = await fetch('/api/sources', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: name, originUrl: url, defaultRatio: 1.33, ratioByKey: {} })
      });
      var res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || ('HTTP ' + r.status));
      sources = res.sources;
      $('newName').value = ''; $('newUrl').value = '';
      $('addForm').style.display = 'none';
      activeId = res.id; renderTabs(); await selectSource(res.id);
      status('\u5DF2\u6DFB\u52A0\u6E90\uFF1A' + name);
    } catch (e) { status('\u6DFB\u52A0\u5931\u8D25\uFF1A' + e.message, true); }
  }

  async function deleteSource() {
    var src = activeSource(); if (!src) return;
    if (!confirm('\u786E\u5B9A\u5220\u9664\u6E90\u300C' + src.name + '\u300D\uFF1F\u6B64\u64CD\u4F5C\u4E0D\u53EF\u64A4\u9500\u3002')) return;
    try {
      var r = await fetch('/api/sources?source=' + encodeURIComponent(src.id), { method: 'DELETE' });
      var res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || ('HTTP ' + r.status));
      sources = res.sources; activeId = sources.length ? sources[0].id : null;
      renderTabs();
      if (activeId) await selectSource(activeId); else $('detail').style.display = 'none';
      status('\u5DF2\u5220\u9664\u6E90');
    } catch (e) { status('\u5220\u9664\u5931\u8D25\uFF1A' + e.message, true); }
  }

  async function uploadPy() {
    var file = $('pyFile').files[0];
    if (!file) { status('\u8BF7\u5148\u9009\u62E9\u672C\u5730 .py \u6587\u4EF6', true); return; }
    if (!/.py$/i.test(file.name)) { status('\u4EC5\u652F\u6301 .py \u811A\u672C\u6587\u4EF6', true); return; }
    var headers = { 'X-File-Name': encodeURIComponent(file.name) };
    var name = $('pyName').value.trim();
    var key = $('pyKey').value.trim();
    if (name) headers['X-Site-Name'] = encodeURIComponent(name);
    if (key) headers['X-Site-Key'] = encodeURIComponent(key);
    status('\u4E0A\u4F20 PY \u811A\u672C\u4E2D\u2026');
    try {
      var r = await fetch('/api/scripts?source=' + encodeURIComponent(activeId), {
        method: 'PUT', headers: headers, body: file
      });
      var res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || ('HTTP ' + r.status));
      $('pyFile').value = '';
      await selectSource(activeId);
      status('PY \u811A\u672C\u5DF2\u6CE8\u5165\u5E76\u7F6E\u9876\uFF1A' + res.pySite.name);
    } catch (e) { status('\u4E0A\u4F20\u5931\u8D25\uFF1A' + e.message, true); }
  }

  async function removePy() {
    if (!confirm('\u786E\u5B9A\u79FB\u9664\u5F53\u524D PY \u7AD9\u70B9\u53CA\u811A\u672C\u6587\u4EF6\uFF1F')) return;
    try {
      var r = await fetch('/api/scripts?source=' + encodeURIComponent(activeId), { method: 'DELETE' });
      var res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || ('HTTP ' + r.status));
      await selectSource(activeId);
      status('\u5DF2\u79FB\u9664 PY \u7AD9\u70B9');
    } catch (e) { status('\u79FB\u9664\u5931\u8D25\uFF1A' + e.message, true); }
  }

  async function saveOrder(order) {
    var r = await fetch('/api/sites/order?source=' + encodeURIComponent(activeId), {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ order: order })
    });
    var res = await r.json();
    if (!r.ok || !res.ok) throw new Error(res.error || ('HTTP ' + r.status));
  }

  async function moveSite(idx, delta) {
    var ids = Array.prototype.map.call(document.querySelectorAll('#rows tr'), function (tr) { return tr.dataset.siteId; });
    var target = idx + delta;
    if (target < 0 || target >= ids.length) return;
    var tmp = ids[idx]; ids[idx] = ids[target]; ids[target] = tmp;
    status('\u8C03\u6574\u6392\u5E8F\u4E2D\u2026');
    try {
      await saveOrder(ids);
      await selectSource(activeId);
      status('\u6392\u5E8F\u5DF2\u4FDD\u5B58\u5E76\u751F\u6548');
    } catch (e) { status('\u6392\u5E8F\u5931\u8D25\uFF1A' + e.message, true); }
  }

  async function resetOrder() {
    try {
      var r = await fetch('/api/sites/order?source=' + encodeURIComponent(activeId), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reset: true })
      });
      var res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || ('HTTP ' + r.status));
      await selectSource(activeId);
      status('\u5DF2\u6062\u590D\u9ED8\u8BA4\u6392\u5E8F');
    } catch (e) { status('\u6062\u590D\u6392\u5E8F\u5931\u8D25\uFF1A' + e.message, true); }
  }

  async function changeSiteDeleted(siteId, deleted) {
    if (deleted && !confirm('\u786E\u5B9A\u4ECE\u8BA2\u9605\u4E2D\u5220\u9664\u7AD9\u70B9\u300C' + siteId + '\u300D\uFF1F\u53EF\u968F\u65F6\u6062\u590D\u3002')) return;
    status(deleted ? '\u5220\u9664\u4E2D\u2026' : '\u6062\u590D\u4E2D\u2026');
    try {
      var r = await fetch('/api/sites?source=' + encodeURIComponent(activeId), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ siteId: siteId, deleted: deleted })
      });
      var res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || ('HTTP ' + r.status));
      await selectSource(activeId);
      status(deleted ? '\u5DF2\u5220\u9664\u7AD9\u70B9' : '\u5DF2\u6062\u590D\u7AD9\u70B9');
    } catch (e) { status('\u64CD\u4F5C\u5931\u8D25\uFF1A' + e.message, true); }
  }

  async function restoreAllSites() {
    try {
      var r = await fetch('/api/sites?source=' + encodeURIComponent(activeId), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ restoreAll: true })
      });
      var res = await r.json();
      if (!r.ok || !res.ok) throw new Error(res.error || ('HTTP ' + r.status));
      await selectSource(activeId);
      status('\u5DF2\u6062\u590D\u5168\u90E8\u7AD9\u70B9');
    } catch (e) { status('\u6062\u590D\u5931\u8D25\uFF1A' + e.message, true); }
  }

  $('defaultRatio').addEventListener('change', function () {
    $('defaultCustom').style.display = this.value === 'custom' ? 'inline-block' : 'none';
  });
  $('saveBtn').addEventListener('click', save);
  $('addBtn').addEventListener('click', function () { $('addForm').style.display = 'block'; });
  $('addCancel').addEventListener('click', function () { $('addForm').style.display = 'none'; });
  $('addConfirm').addEventListener('click', addSource);
  $('deleteBtn').addEventListener('click', deleteSource);
  $('pyUploadBtn').addEventListener('click', uploadPy);
  $('pyRemoveBtn').addEventListener('click', removePy);
  $('restoreAllBtn').addEventListener('click', restoreAllSites);
  $('resetOrderBtn').addEventListener('click', resetOrder);
  document.querySelectorAll('.bulk[data-bulk]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var v = this.getAttribute('data-bulk');
      document.querySelectorAll('.ratio-select').forEach(function (sel) {
        if (v === 'follow') sel.value = 'follow';
        else {
          var p = matchPreset(parseFloat(v)); sel.value = p || 'custom';
          if (!p) sel.nextElementSibling.value = v;
        }
        sel.dispatchEvent(new Event('change'));
      });
    });
  });

  loadSources();
})();
<\/script>
</body>
</html>`;
    module.exports = { ADMIN_HTML: ADMIN_HTML2 };
  }
});

// src/index.js
var import_core = __toESM(require_core(), 1);
var import_admin_html = __toESM(require_admin_html(), 1);
var {
  normalizeConfig,
  findSource,
  getSource,
  siteId,
  getSitesArray,
  safeDecode,
  safeSegment,
  safeFileName,
  baseUrl,
  pySiteApi,
  publicPySite,
  buildPySite,
  applySiteChanges,
  injectStyle,
  siteView,
  cleanRatioMap,
  publicSource
} = import_core.default;
var { ADMIN_HTML } = import_admin_html.default;
var MAX_SCRIPT_SIZE = Number(512 * 1024);
var DEFAULT_UA = "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36";
function json(obj, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      ...extraHeaders
    }
  });
}
__name(json, "json");
function text(s, status = 200, contentType = "text/plain; charset=utf-8") {
  return new Response(s, {
    status,
    headers: { "Content-Type": contentType, "Cache-Control": "no-store" }
  });
}
__name(text, "text");
async function loadConfig(env) {
  const [sourcesRes, settingsRes] = await Promise.all([
    env.DB.prepare("SELECT * FROM sources ORDER BY sort_order ASC, rowid ASC").all(),
    env.DB.prepare("SELECT key, value FROM settings").all()
  ]);
  const settings = {};
  for (const row of settingsRes.results || []) settings[row.key] = row.value;
  const sources = (sourcesRes.results || []).map((row) => ({
    id: row.id,
    name: row.name,
    originUrl: row.origin_url,
    defaultRatio: row.default_ratio,
    ratioByKey: JSON.parse(row.ratio_by_key || "{}"),
    ratioByName: JSON.parse(row.ratio_by_name || "[]"),
    deletedKeys: JSON.parse(row.deleted_keys || "[]"),
    siteOrder: JSON.parse(row.site_order || "[]"),
    pySite: row.py_site ? JSON.parse(row.py_site) : null
  }));
  return normalizeConfig({
    styleType: settings.styleType || "rect",
    userAgent: settings.userAgent || "",
    sources
  });
}
__name(loadConfig, "loadConfig");
async function saveConfig(cfg, env) {
  const stmts = [
    env.DB.prepare("DELETE FROM sources"),
    env.DB.prepare("INSERT OR REPLACE INTO settings (key, value) VALUES ('styleType', ?)").bind(cfg.styleType || "rect"),
    env.DB.prepare("INSERT OR REPLACE INTO settings (key, value) VALUES ('userAgent', ?)").bind(cfg.userAgent || "")
  ];
  cfg.sources.forEach((s, i) => {
    stmts.push(env.DB.prepare(
      `INSERT INTO sources (id, name, origin_url, default_ratio, ratio_by_key, ratio_by_name, deleted_keys, site_order, py_site, sort_order)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
    ).bind(
      s.id,
      s.name,
      s.originUrl || "",
      Number(s.defaultRatio) || 1.33,
      JSON.stringify(s.ratioByKey || {}),
      JSON.stringify(s.ratioByName || []),
      JSON.stringify(s.deletedKeys || []),
      JSON.stringify(s.siteOrder || []),
      s.pySite ? JSON.stringify(s.pySite) : null,
      i
    ));
  });
  await env.DB.batch(stmts);
}
__name(saveConfig, "saveConfig");
async function withScriptsTable(env, fn) {
  try {
    return await fn();
  } catch (e) {
    if (!/no such table:\s*scripts/i.test(String(e && e.message))) throw e;
    await env.DB.prepare(
      "CREATE TABLE IF NOT EXISTS scripts (source_id TEXT NOT NULL, file_name TEXT NOT NULL, content TEXT NOT NULL, updated_at INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (source_id, file_name))"
    ).run();
    return await fn();
  }
}
__name(withScriptsTable, "withScriptsTable");
async function putScript(env, sourceId, fileName, bytes) {
  const sid = safeSegment(sourceId);
  const fn = safeFileName(fileName);
  const content = new TextDecoder("utf-8").decode(bytes);
  await withScriptsTable(env, () => env.DB.prepare(
    "INSERT OR REPLACE INTO scripts (source_id, file_name, content, updated_at) VALUES (?, ?, ?, ?)"
  ).bind(sid, fn, content, Date.now()).run());
}
__name(putScript, "putScript");
async function getScript(env, sourceId, fileName) {
  const sid = safeSegment(sourceId);
  const fn = safeFileName(fileName);
  return withScriptsTable(env, async () => {
    const row = await env.DB.prepare(
      "SELECT content FROM scripts WHERE source_id = ? AND file_name = ?"
    ).bind(sid, fn).first();
    return row ? row.content : null;
  });
}
__name(getScript, "getScript");
async function deleteScript(env, sourceId, fileName) {
  if (!fileName) return;
  await withScriptsTable(env, () => env.DB.prepare(
    "DELETE FROM scripts WHERE source_id = ? AND file_name = ?"
  ).bind(safeSegment(sourceId), safeFileName(fileName)).run());
}
__name(deleteScript, "deleteScript");
async function deleteScriptsBySource(env, sourceId) {
  await withScriptsTable(env, () => env.DB.prepare(
    "DELETE FROM scripts WHERE source_id = ?"
  ).bind(safeSegment(sourceId)).run());
}
__name(deleteScriptsBySource, "deleteScriptsBySource");
async function readTextBody(request, limit = 256 * 1024) {
  const len = Number(request.headers.get("content-length") || 0);
  if (len > limit) throw new Error("\u8BF7\u6C42\u4F53\u8FC7\u5927");
  const buf = await request.arrayBuffer();
  if (buf.byteLength > limit) throw new Error("\u8BF7\u6C42\u4F53\u8FC7\u5927");
  return new TextDecoder("utf-8").decode(buf);
}
__name(readTextBody, "readTextBody");
async function readBinaryBody(request, limit = MAX_SCRIPT_SIZE) {
  const len = Number(request.headers.get("content-length") || 0);
  if (len > limit) throw new Error("\u6587\u4EF6\u8D85\u8FC7\u5927\u5C0F\u4E0A\u9650 " + Math.round(limit / 1024 / 1024) + "MB");
  const buf = await request.arrayBuffer();
  if (buf.byteLength > limit) throw new Error("\u6587\u4EF6\u8D85\u8FC7\u5927\u5C0F\u4E0A\u9650 " + Math.round(limit / 1024 / 1024) + "MB");
  return new Uint8Array(buf);
}
__name(readBinaryBody, "readBinaryBody");
async function fetchSubscription(originUrl, request, cfg) {
  const upstream = await fetch(originUrl, {
    headers: { "User-Agent": request.headers.get("user-agent") || cfg.userAgent || DEFAULT_UA },
    redirect: "follow"
  });
  if (!upstream.ok) throw new Error("\u4E0A\u6E38\u8FD4\u56DE HTTP " + upstream.status);
  return await upstream.json();
}
__name(fetchSubscription, "fetchSubscription");
function checkAdminToken(request, env, url) {
  const token = env.ADMIN_TOKEN;
  if (!token) return null;
  const supplied = request.headers.get("x-admin-token") || (request.headers.get("authorization") || "").replace(/^Bearer\s+/i, "") || url.searchParams.get("token") || "";
  if (supplied === token) return null;
  return text("\u9700\u8981\u7BA1\u7406\u4EE4\u724C\uFF1A\u8BF7\u5728 URL \u52A0 ?token=... \u6216\u8BF7\u6C42\u5934 x-admin-token", 401);
}
__name(checkAdminToken, "checkAdminToken");
var index_default = {
  async fetch(request, env) {
    const url = new URL(request.url);
    const pathname = url.pathname;
    const method = request.method.toUpperCase();
    const base = baseUrl(request);
    try {
      if (pathname === "/admin") {
        const denied = checkAdminToken(request, env, url);
        if (denied) return denied;
        return text(ADMIN_HTML, 200, "text/html; charset=utf-8");
      }
      if (pathname.startsWith("/py/") && method === "GET") {
        const parts = pathname.slice(4).split("/").filter(Boolean).map(safeDecode);
        if (parts.length !== 2) return json({ error: "\u811A\u672C\u8DEF\u5F84\u65E0\u6548" }, 400);
        const content = await getScript(env, parts[0], parts[1]);
        if (content === null) return json({ error: "\u811A\u672C\u4E0D\u5B58\u5728" }, 404);
        return new Response(content, {
          headers: {
            "Content-Type": "text/x-python; charset=utf-8",
            "Cache-Control": "no-store",
            "Access-Control-Allow-Origin": "*"
          }
        });
      }
      const isApi = pathname.startsWith("/api/");
      if (isApi) {
        const denied = checkAdminToken(request, env, url);
        if (denied) return denied;
      }
      const cfg = await loadConfig(env);
      if (pathname === "/api/sources" && method === "GET") {
        return json({ sources: cfg.sources.map(publicSource) });
      }
      if (pathname === "/api/sources" && method === "POST") {
        const body = JSON.parse(await readTextBody(request));
        if (!body.name || !String(body.name).trim()) return json({ ok: false, error: "\u6E90\u540D\u79F0\u4E0D\u80FD\u4E3A\u7A7A" }, 400);
        const id = body.id && cfg.sources.some((s) => s.id === body.id) ? body.id : "src_" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
        const src2 = {
          id,
          name: String(body.name).trim(),
          originUrl: String(body.originUrl || "").trim(),
          defaultRatio: Number(body.defaultRatio) || 1.33,
          ratioByKey: cleanRatioMap(body.ratioByKey),
          ratioByName: Array.isArray(body.ratioByName) ? body.ratioByName : []
        };
        const idx = cfg.sources.findIndex((s) => s.id === id);
        if (idx >= 0) cfg.sources[idx] = { ...cfg.sources[idx], ...src2 };
        else cfg.sources.push({ ...src2, deletedKeys: [], pySite: null, siteOrder: [] });
        await saveConfig(cfg, env);
        return json({ ok: true, id, sources: cfg.sources.map(publicSource) });
      }
      if (pathname === "/api/sources" && method === "DELETE") {
        const id = url.searchParams.get("source");
        cfg.sources = cfg.sources.filter((s) => s.id !== id);
        await saveConfig(cfg, env);
        await deleteScriptsBySource(env, id);
        return json({ ok: true, sources: cfg.sources.map(publicSource) });
      }
      if (pathname === "/api/sites/order" && method === "POST") {
        const src2 = findSource(cfg, url.searchParams.get("source") || url.searchParams.get("id"));
        if (!src2) return json({ ok: false, error: "\u672A\u627E\u5230\u6307\u5B9A\u6E90" }, 400);
        const body = JSON.parse(await readTextBody(request));
        if (body.reset === true) {
          src2.siteOrder = [];
        } else if (Array.isArray(body.order)) {
          const seen = /* @__PURE__ */ new Set();
          src2.siteOrder = body.order.map((x) => String(x || "").trim()).filter((x) => x && !seen.has(x) && seen.add(x));
        } else {
          return json({ ok: false, error: "\u7F3A\u5C11 order \u6570\u7EC4" }, 400);
        }
        await saveConfig(cfg, env);
        return json({ ok: true, siteOrder: src2.siteOrder });
      }
      if (pathname === "/api/sites" && method === "POST") {
        const src2 = findSource(cfg, url.searchParams.get("source") || url.searchParams.get("id"));
        if (!src2) return json({ ok: false, error: "\u672A\u627E\u5230\u6307\u5B9A\u6E90" }, 400);
        const body = JSON.parse(await readTextBody(request));
        if (body.restoreAll === true) {
          src2.deletedKeys = [];
        } else {
          const sid = String(body.siteId || "").trim();
          if (!sid) return json({ ok: false, error: "\u7F3A\u5C11 siteId" }, 400);
          const set = new Set(src2.deletedKeys);
          if (body.deleted === false) set.delete(sid);
          else set.add(sid);
          src2.deletedKeys = Array.from(set);
        }
        await saveConfig(cfg, env);
        return json({ ok: true, deletedKeys: src2.deletedKeys });
      }
      if (pathname === "/api/scripts" && method === "PUT") {
        const src2 = findSource(cfg, url.searchParams.get("source"));
        if (!src2) return json({ ok: false, error: "\u672A\u627E\u5230\u6307\u5B9A\u6E90" }, 400);
        const rawName = safeDecode(request.headers.get("x-file-name") || "");
        if (!/\.py$/i.test(rawName)) return json({ ok: false, error: "\u4EC5\u652F\u6301 .py \u811A\u672C\u6587\u4EF6" }, 400);
        const fileName = safeFileName(rawName);
        const stem = fileName.replace(/\.py$/i, "");
        let buf;
        try {
          buf = await readBinaryBody(request, MAX_SCRIPT_SIZE);
        } catch (e) {
          return json({ ok: false, error: e.message }, 413);
        }
        if (!buf.length) return json({ ok: false, error: "\u811A\u672C\u5185\u5BB9\u4E0D\u80FD\u4E3A\u7A7A" }, 400);
        await putScript(env, src2.id, fileName, buf);
        if (src2.pySite && src2.pySite.fileName && src2.pySite.fileName !== fileName) {
          await deleteScript(env, src2.id, src2.pySite.fileName);
          const oldPyId = "key:" + src2.pySite.key;
          src2.siteOrder = (src2.siteOrder || []).filter((id) => id !== oldPyId);
        }
        const customName = safeDecode(request.headers.get("x-site-name") || "").trim();
        const customKey = safeDecode(request.headers.get("x-site-key") || "").trim();
        src2.pySite = {
          sourceId: src2.id,
          fileName,
          name: customName || stem,
          key: customKey || "py_" + stem,
          searchable: 1,
          quickSearch: 1,
          filterable: 1
        };
        const pyId = "key:" + src2.pySite.key;
        src2.siteOrder = [pyId, ...(src2.siteOrder || []).filter((id) => id !== pyId)];
        await saveConfig(cfg, env);
        return json({ ok: true, pySite: publicPySite(src2.pySite, base) });
      }
      if (pathname === "/api/scripts" && method === "DELETE") {
        const src2 = findSource(cfg, url.searchParams.get("source"));
        if (!src2) return json({ ok: false, error: "\u672A\u627E\u5230\u6307\u5B9A\u6E90" }, 400);
        if (src2.pySite) {
          await deleteScript(env, src2.id, src2.pySite.fileName);
          const pyId = "key:" + src2.pySite.key;
          src2.siteOrder = (src2.siteOrder || []).filter((id) => id !== pyId);
        }
        src2.pySite = null;
        await saveConfig(cfg, env);
        return json({ ok: true });
      }
      if (pathname === "/api/sites" && method === "GET") {
        const src2 = getSource(cfg, url.searchParams.get("source"));
        if (!src2) return json({ error: "\u6CA1\u6709\u914D\u7F6E\u4EFB\u4F55\u6E90" }, 400);
        if (!src2.originUrl) return json({ error: "\u8BE5\u6E90\u672A\u914D\u7F6E\u8BA2\u9605\u5730\u5740" }, 400);
        try {
          const data = await fetchSubscription(src2.originUrl, request, cfg);
          const sites = applySiteChanges(data, src2, base);
          return json({
            id: src2.id,
            name: src2.name,
            originUrl: src2.originUrl,
            defaultRatio: src2.defaultRatio,
            sites: sites.map((s) => siteView(s, src2, !!(src2.pySite && s.api === pySiteApi(src2.pySite, base)))),
            deletedKeys: src2.deletedKeys,
            siteOrder: src2.siteOrder,
            pySite: publicPySite(src2.pySite, base)
          });
        } catch (e) {
          return json({ error: "\u62C9\u53D6\u539F\u59CB\u8BA2\u9605\u5931\u8D25\uFF1A" + e.message }, 502);
        }
      }
      const sourceId = pathname.startsWith("/s/") ? safeDecode(pathname.slice(3)) : url.searchParams.get("source");
      const src = getSource(cfg, sourceId);
      if (!src) return text("\u6CA1\u6709\u914D\u7F6E\u4EFB\u4F55\u6E90\uFF0C\u8BF7\u8BBF\u95EE /admin \u6DFB\u52A0", 400);
      const originUrl = url.searchParams.get("url") || src.originUrl;
      if (!originUrl) return text("\u8BE5\u6E90\u672A\u914D\u7F6E\u8BA2\u9605\u5730\u5740\uFF0C\u8BF7\u8BBF\u95EE /admin \u914D\u7F6E", 400);
      try {
        const data = await fetchSubscription(originUrl, request, cfg);
        if (url.searchParams.get("debug") === "1") {
          const sites = applySiteChanges(data, src, base);
          return json(sites.map((s) => siteView(s, src, false)));
        }
        injectStyle(data, src, cfg.styleType, base);
        return json(data);
      } catch (e) {
        return text("\u62C9\u53D6\u539F\u59CB\u8BA2\u9605\u5931\u8D25\uFF1A" + e.message, 502);
      }
    } catch (e) {
      console.error("[worker error]", e.stack || e);
      return json({ ok: false, error: "\u670D\u52A1\u5F02\u5E38\uFF1A" + e.message }, 500);
    }
  }
};
export {
  index_default as default
};
