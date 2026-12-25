/**
 * GetAV OK影视 JS 源（QuickJS / T3 接口）[ok-1223]
 *
 * 由上传的 CatVod 版 GetAV JS 修适配 OK影视：
 * - 原版坏处：只有 var rule 无 export，OK 加载器取不到对象；
 *   用 req() 同步取数，OK 宿主 req 是异步 Promise 包装，拿到空对象；
 *   分类只有热门/最新/“无码”(实为 censored 有码，标反了)+题材 TOP20，
 *   与站点导航不对齐；HTML 正则刮卡片脆弱。
 * - 本版：export default {init,home,homeVod,category,detail,search,
 *   play,proxy,isVideo,sniffer}；同步网络走宿主全局
 *   http(url,{async:false})；数据改走站内 JSON API（与已验证的
 *   getav.py [v6-1221] 同接口同分类同线路序）：
 *   /api/movies 列表、/api/search 搜索、/api/genres 题材、
 *   /api/movies/{番号小写} 详情、六个探索索引端点。
 * - 门控（实测）：封面/播放 CDN 对 okhttp UA 403，浏览器 UA 200；
 *   播放需 getav 域 Referer。故封面直连+@User-Agent=Mozilla/5.0
 *   后缀（无空格，不走同步封面代理，零 JS 回源阻塞），播放
 *   header 带浏览器 UA+Referer；另设「代理」线经宿主 proxy
 *   回源改写 playlist/key/分片。proxy 地址不带 siteKey
 *   （webhtv 见 siteKey 查不到站点返回 SpiderNull，半糖实证）。
 * - 线路序（用户 2026-12-21 定）：无码→正片→预览→代理→磁力；
 *   画质序 4K→1080P→720P→480P→240P。
 * 配置见同目录 getav.json（type:3，api 指向本文件，ext 可空，
 * filterable:1）。
 */

var VERSION = "ok-1223";
// 官方发布页 getav.info（2026-12-23）：net 主站，me/live/co/ws
// 备用；top 已不在官方清单且本地连接失败，删。JS 同步请求没法
// 并发竞速，排序把本地通的放前、net 垫底，单请求超时降 8 秒，
// 避免前几个镜像被真机网络拦时串行超时拖死整源（py v7 同因）。
var HOSTS = ["https://getav.me", "https://getav.ws", "https://getav.co",
             "https://getav.live", "https://getav.net"];
var STATIC_HOST = "https://static.worldstatic.com";
var UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 " +
         "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36";
var PIC_UA = "Mozilla/5.0";
var TIMEOUT_MS = 8000;
var PAGE_SIZE = 30;
var ENTITY_PAGE_SIZE = 100;
var ENTITY_MAX = 1000;
var ENTITY_LINE_SIZE = 200;
var ENTITY_DEADLINE_MS = 25000;

var CATEGORIES = [
  { tid: "latest", name: "最新", fixed: { sortBy: "newest" } },
  { tid: "popular", name: "热门", fixed: { sortBy: "popular" } },
  { tid: "new-releases", name: "新片上市", fixed: { sortBy: "releaseDate" } },
  { tid: "censored", name: "有码", fixed: { category: "censored" } },
  { tid: "uncensored", name: "无码", fixed: { category: "uncensored" } },
  { tid: "ai-uc", name: "AI去码", fixed: { source: "uc" } },
  { tid: "subtitle", name: "字幕",
    fixed: { category: "subtitle", subtitleType: "refined" } },
  { tid: "4k", name: "4K", fixed: { category: "4k" } },
  { tid: "genres", name: "题材", fixed: {} }
];
var ENTITY_CATEGORIES = [
  { tid: "stars", name: "演员", ep: "stars", key: "stars" },
  { tid: "studios", name: "片商", ep: "studios", key: "studios" },
  { tid: "publishers", name: "发行商", ep: "publishers", key: "publishers" },
  { tid: "series", name: "系列", ep: "series", key: "series" },
  { tid: "codes", name: "番号", ep: "codes", key: "codes" },
  { tid: "directors", name: "导演", ep: "directors", key: "directors" }
];
var GENRE_GROUPS = [
  ["body", "身材外貌"], ["role", "角色身份"], ["story", "剧情设定"],
  ["action", "玩法动作"], ["style", "风格类型"], ["format", "形式规格"],
  ["other", "其他"]
];
var SUBTITLE_TYPES = [["refined", "精校字幕"], ["", "全部字幕"],
                      ["machine", "机翻字幕"]];
var SORTS = [["releaseDate", "发布日"], ["popular", "热门"],
             ["views", "播放量"], ["likes", "点赞"],
             ["rating", "评分"], ["newest", "最新入库"],
             ["duration", "时长"]];
var TIER_ORDER = [2160, 1080, 720, 480, 240];
var VERSION_NAMES = { "raw": "正片", "uc-u": "无码", "uc-ltx": "无码LTX",
                      "uc-uc": "无码UC", "cn": "中字" };

var state = { host: HOSTS[0], genres: null, entityCache: {} };

function log(msg) {
  try { print("[GetAV] " + msg); } catch (e) {}
}
function clean(s) {
  return String(s === undefined || s === null ? "" : s)
    .replace(/[$#\r\n]+/g, " ").replace(/^\s+|\s+$/g, "");
}
function intVal(v, dft) {
  var n = parseInt(v, 10);
  return isNaN(n) ? dft : n;
}

/* ---------- 网络层（OK 同步 http） ---------- */

function rawReq(url, options) {
  // OK影视：全局 http async:false 走 Java 同步请求，返回
  // {code,headers,content}。不要用 req——OK 加载时 req 被改成
  // 异步 Promise 包装，同步入口拿到空对象（原版坏处之一）。
  if (typeof http === "function") {
    var opt = {};
    for (var k in options) {
      if (Object.prototype.hasOwnProperty.call(options, k)) opt[k] = options[k];
    }
    opt.async = false;
    return http(url, opt);
  }
  if (typeof req === "function") return req(url, options);
  throw new Error("当前壳不支持 JS 同步网络请求");
}

function respText(resp) {
  if (!resp || typeof resp !== "object") return "";
  var c = resp.content !== undefined ? resp.content : resp.body;
  if (c === undefined || c === null) return "";
  return typeof c === "string" ? c : String(c);
}
function respCode(resp) {
  if (!resp || typeof resp !== "object") return 0;
  return Number(resp.code !== undefined && resp.code !== null
    ? resp.code : resp.status) || 0;
}

function apiHost(host, path) {
  try {
    var resp = rawReq(host + path, {
      method: "get",
      headers: {
        "User-Agent": UA,
        "Referer": host + "/zh",
        "Accept": "application/json,text/plain,*/*"
      },
      timeout: TIMEOUT_MS
    });
    if (respCode(resp) !== 200) return null;
    var data = JSON.parse(respText(resp));
    if (data && data.success) return data.data;
  } catch (e) { log("api 失败 " + host + path + " : " + e); }
  return null;
}

function api(path) {
  var hosts = [state.host];
  for (var i = 0; i < HOSTS.length; i++) {
    if (HOSTS[i] !== state.host) hosts.push(HOSTS[i]);
  }
  for (var j = 0; j < hosts.length; j++) {
    var data = apiHost(hosts[j], path);
    if (data !== null && data !== undefined) {
      state.host = hosts[j];
      return data;
    }
  }
  return null;
}

function qs(params) {
  var parts = [];
  for (var k in params) {
    if (!Object.prototype.hasOwnProperty.call(params, k)) continue;
    var v = params[k];
    if (v === "" || v === null || v === undefined) continue;
    parts.push(k + "=" + encodeURIComponent(String(v)));
  }
  return parts.join("&");
}

/* ---------- 列表 ---------- */

function picUrl(movie) {
  var img = String((movie && (movie.localImg || movie.img ||
    movie.posterUrl)) || "").replace(/^\s+|\s+$/g, "");
  if (!img) return "";
  if (img.indexOf("//") === 0) img = "https:" + img;
  else if (img.indexOf("/") === 0) img = STATIC_HOST + img;
  // 封面直连+UA 后缀（py 版实测可过 okhttp 403 门控），
  // 不走同步封面代理，避免 QuickJS 单线程阻塞详情/播放。
  if (img.indexOf("@User-Agent=") < 0) img += "@User-Agent=" + PIC_UA;
  return img;
}

function card(movie) {
  var title = clean(movie.title);
  var code = String(movie.id || "");
  if (code && title.toUpperCase().indexOf(code.toUpperCase()) !== 0) {
    title = code + " " + title;
  }
  var remarks = [];
  var date = String(movie.date || "").substring(0, 10);
  if (date) remarks.push(date);
  var dur = String(movie.durationFormatted || "");
  if (dur) remarks.push(dur.split(".")[0]);
  if (movie.views) remarks.push("▶" + movie.views);
  return {
    vod_id: code,
    vod_name: title.substring(0, 120),
    vod_pic: picUrl(movie),
    vod_remarks: remarks.join(" ")
  };
}

function listResult(data, pg) {
  if (!data || typeof data !== "object") {
    return { list: [], page: pg, pagecount: pg, limit: PAGE_SIZE, total: 0 };
  }
  var movies = data.movies || [];
  var list = [];
  for (var i = 0; i < movies.length; i++) {
    if (movies[i] && movies[i].id) list.push(card(movies[i]));
  }
  return {
    list: list,
    page: intVal(data.page, pg),
    pagecount: intVal(data.totalPages, pg),
    limit: intVal(data.limit, PAGE_SIZE),
    total: intVal(data.total, list.length)
  };
}

function allGenres() {
  if (state.genres === null) {
    state.genres = [];
    var data = api("/api/genres?limit=500");
    if (data && typeof data === "object") {
      var gs = data.genres || [];
      for (var i = 0; i < gs.length; i++) {
        var g = gs[i];
        var name = g.originalName || g.name;
        if (g.id && name) {
          state.genres.push({
            id: String(g.id), name: String(name),
            group: String(g.group || "other"),
            count: intVal(g.movieCount, 0)
          });
        }
      }
      state.genres.sort(function (a, b) { return b.count - a.count; });
    }
  }
  return state.genres;
}

/* ---------- 探索索引 ---------- */

function entityCard(ep, item) {
  var name = clean(item.originalName || item.name || item.id);
  var pic = "";
  var avatar = item.localAvatar || item.avatar || "";
  if (avatar) pic = picUrl({ localImg: avatar });
  else {
    var recents = item.recentMovies || [];
    for (var i = 0; i < recents.length; i++) {
      if (recents[i] && recents[i].localImg) {
        pic = picUrl(recents[i]);
        break;
      }
    }
  }
  return {
    vod_id: "ent:" + ep + ":" + item.id,
    vod_name: name.substring(0, 120),
    vod_pic: pic,
    vod_remarks: item.movieCount ? item.movieCount + " 部" : ""
  };
}

function entityList(tid, pg) {
  for (var i = 0; i < ENTITY_CATEGORIES.length; i++) {
    var cat = ENTITY_CATEGORIES[i];
    if (cat.tid !== tid) continue;
    var data = api("/api/" + cat.ep + "?" +
      qs({ page: pg, limit: PAGE_SIZE }));
    if (!data || typeof data !== "object") break;
    var items = data[cat.key] || [];
    var list = [];
    for (var j = 0; j < items.length; j++) {
      if (items[j] && items[j].id) list.push(entityCard(cat.ep, items[j]));
    }
    var pag = data.pagination || {};
    return {
      list: list, page: pg,
      pagecount: intVal(pag.totalPages || data.totalPages, pg),
      limit: PAGE_SIZE,
      total: intVal(pag.total || data.total, list.length)
    };
  }
  return { list: [], page: pg, pagecount: pg, limit: PAGE_SIZE, total: 0 };
}

function entityDetail(ep, entityId) {
  var cacheKey = ep + ":" + entityId;
  if (state.entityCache[cacheKey]) {
    return { list: [state.entityCache[cacheKey]] };
  }
  function page(pg) {
    return api("/api/" + ep + "/" + encodeURIComponent(entityId) +
      "?" + qs({ page: pg, limit: ENTITY_PAGE_SIZE }));
  }
  var data = page(1);
  if (!data || typeof data !== "object") return { list: [] };
  var pag = data.pagination || {};
  var total = intVal(data.movieCount || pag.total, 0);
  var totalPages = intVal(pag.totalPages, 1);
  var maxPages = Math.max(1, Math.floor(ENTITY_MAX / ENTITY_PAGE_SIZE));
  var wantPages = Math.min(totalPages, maxPages);
  var pages = { 1: data };
  var deadline = Date.now() + ENTITY_DEADLINE_MS;
  // JS 同步串行拉页（无并发），带总时限，拉不到降级展示已拉到的
  for (var pg = 2; pg <= wantPages; pg++) {
    if (Date.now() > deadline) break;
    var pd = page(pg);
    if (pd && typeof pd === "object") pages[pg] = pd;
  }
  var movies = [], seen = {};
  var pageNums = Object.keys(pages).map(Number)
    .sort(function (a, b) { return a - b; });
  for (var i = 0; i < pageNums.length; i++) {
    var ms = pages[pageNums[i]].movies || [];
    for (var j = 0; j < ms.length; j++) {
      if (!ms[j] || !ms[j].id) continue;
      var mid = String(ms[j].id);
      if (seen[mid]) continue;
      seen[mid] = 1;
      movies.push(ms[j]);
    }
  }
  movies = movies.slice(0, ENTITY_MAX);
  var name = clean(data.originalName || data.name || entityId);
  var episodes = movies.map(function (m) {
    return clean(m.id) + "$entmovie|" + encodeURIComponent(String(m.id));
  });
  var playFrom = [], playUrl = [];
  if (episodes.length <= ENTITY_LINE_SIZE) {
    playFrom = ["作品"];
    playUrl = [episodes.join("#")];
  } else {
    for (var k = 0; k < episodes.length; k += ENTITY_LINE_SIZE) {
      var chunk = episodes.slice(k, k + ENTITY_LINE_SIZE);
      playFrom.push("作品" + (k + 1) + "-" + (k + chunk.length));
      playUrl.push(chunk.join("#"));
    }
  }
  var pic = "";
  if (data.localAvatar || data.avatar) {
    pic = picUrl({ localImg: data.localAvatar || data.avatar });
  } else if (movies.length) pic = picUrl(movies[0]);
  if (!total) total = movies.length;
  var remarks = "[" + VERSION + "] 共 " + total + " 部";
  if (total > ENTITY_MAX && movies.length >= ENTITY_MAX) {
    remarks += "（已列前 " + movies.length + " 部，上限" +
      ENTITY_MAX + "，更多用搜索）";
  } else if (movies.length < Math.min(total, ENTITY_MAX)) {
    remarks += "（已列 " + movies.length +
      " 部，部分分页拉取失败，重开重试）";
  }
  var vod = {
    vod_id: "ent:" + ep + ":" + entityId,
    vod_name: name.substring(0, 120),
    vod_pic: pic,
    vod_remarks: remarks,
    vod_content: clean(data.description),
    vod_play_from: playFrom.join("$$$"),
    vod_play_url: playUrl.join("$$$")
  };
  if (pageNums.length >= wantPages &&
      movies.length >= Math.min(total, ENTITY_MAX)) {
    if (Object.keys(state.entityCache).length > 20) state.entityCache = {};
    state.entityCache[cacheKey] = vod;
  }
  return { list: [vod] };
}

/* ---------- 详情与播放 ---------- */

function absUrl(u) {
  u = String(u || "").replace(/^\s+|\s+$/g, "");
  if (u.indexOf("//") === 0) return "https:" + u;
  if (u.indexOf("/") === 0) return STATIC_HOST + u;
  return u;
}

function m3u8Suffix(u) {
  u = String(u || "");
  if (/\.m3u8(?:[?#]|$)/i.test(u)) return u;
  var i = u.length;
  var q = u.indexOf("?"), h = u.indexOf("#");
  if (q !== -1 && q < i) i = q;
  if (h !== -1 && h < i) i = h;
  var path = u.substring(0, i), rest = u.substring(i);
  if (/\.txt$/i.test(path)) path = path.replace(/\.txt$/i, ".m3u8");
  else path = path + ".m3u8";
  return path + rest;
}

function proxyUrl(target) {
  // 宿主本地 proxy 地址，绝不带 siteKey（webhtv 实证带了必死），
  // 靠宿主 recent 路由到当前浏览的本源。
  if (typeof getProxy !== "function") return "";
  try {
    var base = getProxy(true);
    if (!base) return "";
    return base + (base.indexOf("?") >= 0 ? "&" : "?") +
      "type=play&url=" + encodeURIComponent(target);
  } catch (e) { return ""; }
}

function tierLabel(tier) { return tier === 2160 ? "4K" : tier + "P"; }
function sortedTiers(tiers) {
  return Object.keys(tiers).map(Number).sort(function (a, b) {
    var ia = TIER_ORDER.indexOf(a), ib = TIER_ORDER.indexOf(b);
    return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib);
  });
}

function detailVod(code) {
  if (code.indexOf("ent:") === 0) {
    var parts = code.split(":");
    if (parts.length === 3) return entityDetail(parts[1], parts[2]);
    return { list: [] };
  }
  var data = api("/api/movies/" + encodeURIComponent(code.toLowerCase()));
  if (!data || typeof data !== "object") return { list: [] };
  var groups = {};
  function addSource(version, tier, url) {
    if (!url) return;
    if (!groups[version]) groups[version] = {};
    if (!groups[version][tier]) groups[version][tier] = url;
  }
  var sources = data.videoSources || [];
  for (var i = 0; i < sources.length; i++) {
    var vs = sources[i];
    if (!vs || typeof vs !== "object") continue;
    var typ = String(vs.type || "").toLowerCase();
    var m = /^(.+?)_(240|480|720|1080)p$/.exec(typ);
    if (m) addSource(m[1], parseInt(m[2], 10), absUrl(vs.url));
    else if (/_4k$/.test(typ)) {
      addSource(typ.substring(0, typ.length - 3), 2160, absUrl(vs.url));
    }
  }
  var fallbacks = [
    ["localM3u8Path", "raw", 1080], ["localM3u8PathUc", "uc-u", 720],
    ["localM3u8PathCn", "cn", 720], ["localM3u8Path4k", "raw", 2160]
  ];
  for (var f = 0; f < fallbacks.length; f++) {
    if (data[fallbacks[f][0]]) {
      addSource(fallbacks[f][1], fallbacks[f][2],
        absUrl(data[fallbacks[f][0]]));
    }
  }
  // 线路序：无码（变体整体在前）→正片/中字→预览→代理→磁力
  var ucVersions = Object.keys(groups)
    .filter(function (v) { return v.indexOf("uc-") === 0; }).sort();
  var restVersions = Object.keys(groups)
    .filter(function (v) { return ucVersions.indexOf(v) < 0; })
    .sort(function (a, b) {
      if ((a !== "raw") !== (b !== "raw")) return a === "raw" ? -1 : 1;
      return a < b ? -1 : 1;
    });
  var versions = ucVersions.concat(restVersions);
  var playFrom = [], playUrl = [];
  versions.forEach(function (version) {
    var tiers = groups[version];
    var eps = sortedTiers(tiers).map(function (t) {
      return tierLabel(t) + "$play|" + encodeURIComponent(tiers[t]);
    });
    if (eps.length) {
      playFrom.push(VERSION_NAMES[version] || version);
      playUrl.push(eps.join("#"));
    }
  });
  var preview = data.previewVideoUrl || data.previewVideoUrlUc;
  if (preview) {
    playFrom.push("预览");
    playUrl.push("预览$play|" + encodeURIComponent(absUrl(preview)));
  }
  var proxyEps = [];
  versions.forEach(function (version) {
    var tiers = groups[version];
    var tier = sortedTiers(tiers)[0];
    proxyEps.push((VERSION_NAMES[version] || version) + tierLabel(tier) +
      "$proxy|" + encodeURIComponent(tiers[tier]));
  });
  if (proxyEps.length) {
    playFrom.push("代理");
    playUrl.push(proxyEps.join("#"));
  }
  var magnets = (data.magnets || []).filter(function (mm) {
    return mm && typeof mm === "object" && mm.link;
  });
  if (magnets.length) {
    var meps = magnets.slice(0, 20).map(function (mm) {
      var label = clean(mm.size || "磁力");
      if (mm.hasSubtitle) label += "·字幕";
      return label + "$magnet|" + encodeURIComponent(String(mm.link));
    });
    playFrom.push("磁力");
    playUrl.push(meps.join("#"));
  }
  var stars = (data.stars || []).map(function (s) {
    return s && typeof s === "object"
      ? String(s.shareName || s.name || "") : "";
  }).filter(Boolean);
  var genres = (data.genres || []).map(function (g) {
    return g && typeof g === "object" ? String(g.name || "") : "";
  }).filter(Boolean);
  var date = String(data.date || "").substring(0, 10);
  var remarks = "[" + VERSION + "]";
  if (data.rating) remarks += " ★" + data.rating;
  var dur = String(data.durationFormatted || "");
  if (dur) remarks += " " + dur.split(".")[0];
  if (data.views) remarks += " ▶" + data.views;
  if (data.likes) remarks += " ♥" + data.likes;
  return { list: [{
    vod_id: String(data.id || code),
    vod_name: clean(data.title).substring(0, 120),
    vod_pic: picUrl(data),
    vod_remarks: remarks,
    vod_year: date.substring(0, 4),
    vod_area: (data.publisher && data.publisher.name) || "",
    vod_actor: stars.join(","),
    vod_director: (data.director && data.director.name) || "",
    vod_content: clean(data.plot || data.description),
    type_name: genres.join(","),
    vod_play_from: playFrom.join("$$$"),
    vod_play_url: playUrl.join("$$$")
  }] };
}

function playResult(url) {
  return JSON.stringify({
    parse: 0, url: url || "",
    header: { "User-Agent": UA, "Referer": state.host + "/" }
  });
}

/* ---------- OK 入口 ---------- */

function init(ext) {
  if (ext && typeof ext === "object" &&
      Object.prototype.hasOwnProperty.call(ext, "ext")) ext = ext.ext;
  var options = {};
  if (ext && typeof ext === "object") options = ext;
  else if (typeof ext === "string" && ext.replace(/^\s+|\s+$/g, "").charAt(0) === "{") {
    try { options = JSON.parse(ext); } catch (e) { options = {}; }
  }
  if (options && options.host &&
      /^https?:\/\//.test(String(options.host))) {
    state.host = String(options.host).replace(/\/+$/, "");
  }
  return null;
}

function home(filter) {
  var classes = CATEGORIES.map(function (c) {
    return { type_id: c.tid, type_name: c.name };
  }).concat(ENTITY_CATEGORIES.map(function (c) {
    return { type_id: c.tid, type_name: c.name };
  }));
  var result = { "class": classes };
  if (filter) {
    var filters = {};
    var sortFilter = { key: "sort", name: "排序",
      value: SORTS.map(function (s) { return { n: s[1], v: s[0] }; }) };
    var yearValues = [{ n: "全部", v: "" }];
    for (var y = 2027; y >= 2015; y--) {
      yearValues.push({ n: String(y), v: String(y) });
    }
    var yearFilter = { key: "year", name: "年份", value: yearValues };
    var genres = allGenres();
    var genreFilter = null;
    if (genres.length) {
      genreFilter = { key: "genre", name: "题材",
        value: [{ n: "全部", v: "" }].concat(
          genres.slice(0, 48).map(function (g) {
            return { n: g.name, v: g.id };
          })) };
    }
    var subtitleFilter = { key: "subtitleType", name: "字幕档",
      value: SUBTITLE_TYPES.map(function (s) {
        return { n: s[1], v: s[0] };
      }) };
    CATEGORIES.forEach(function (cat) {
      if (cat.tid === "genres") {
        var items = [sortFilter];
        GENRE_GROUPS.forEach(function (grp) {
          var values = genres.filter(function (g) {
            return g.group === grp[0];
          });
          if (values.length) {
            items.push({ key: "genre_" + grp[0], name: grp[1],
              value: [{ n: "全部", v: "" }].concat(
                values.map(function (g) {
                  return { n: g.name, v: g.id };
                })) });
          }
        });
        items.push(yearFilter);
        filters[cat.tid] = items;
        return;
      }
      var its = [sortFilter, yearFilter];
      if (genreFilter) its.splice(1, 0, genreFilter);
      if (cat.tid === "subtitle") its.unshift(subtitleFilter);
      filters[cat.tid] = its;
    });
    result.filters = filters;
  }
  return JSON.stringify(result);
}

function homeVod() {
  var data = api("/api/movies?" +
    qs({ page: 1, limit: PAGE_SIZE, sortBy: "newest" }));
  return JSON.stringify({ list: listResult(data, 1).list });
}

function category(tid, pg, filter, extend) {
  pg = Math.max(intVal(pg, 1), 1);
  tid = String(tid === undefined || tid === null ? "" : tid);
  for (var i = 0; i < ENTITY_CATEGORIES.length; i++) {
    if (ENTITY_CATEGORIES[i].tid === tid) {
      return JSON.stringify(entityList(tid, pg));
    }
  }
  var params = { page: pg, limit: PAGE_SIZE };
  for (var j = 0; j < CATEGORIES.length; j++) {
    if (CATEGORIES[j].tid === tid) {
      var fixed = CATEGORIES[j].fixed;
      for (var k in fixed) {
        if (Object.prototype.hasOwnProperty.call(fixed, k)) {
          params[k] = fixed[k];
        }
      }
      break;
    }
  }
  var ext = (extend && typeof extend === "object") ? extend : {};
  if (ext.sort) params.sortBy = ext.sort;
  if (ext.genre) params.genre = ext.genre;
  var picked = [];
  GENRE_GROUPS.forEach(function (grp) {
    if (ext["genre_" + grp[0]]) picked.push(String(ext["genre_" + grp[0]]));
  });
  if (picked.length) {
    delete params.genre;
    params.genres = picked.join(",");
  }
  if (ext.year) params.year = ext.year;
  if (Object.prototype.hasOwnProperty.call(ext, "subtitleType")) {
    if (ext.subtitleType) params.subtitleType = ext.subtitleType;
    else delete params.subtitleType;
  }
  return JSON.stringify(listResult(api("/api/movies?" + qs(params)), pg));
}

function detail(id) {
  try {
    return JSON.stringify(detailVod(String(
      Array.isArray(id) ? id[0] : id)));
  } catch (e) {
    log("详情失败 " + id + " : " + e);
    return JSON.stringify({ list: [], msg: "详情加载失败，请稍后重试" });
  }
}

function search(wd, quick, pg) {
  pg = Math.max(intVal(pg, 1), 1);
  var data = api("/api/search?" +
    qs({ q: String(wd || ""), page: pg, limit: PAGE_SIZE }));
  return JSON.stringify(listResult(data, pg));
}

function play(flag, id, flags) {
  var raw = String(id === undefined || id === null ? "" : id);
  if (raw.indexOf("entmovie|") === 0) {
    var code = decodeURIComponent(raw.substring(9));
    var data = api("/api/movies/" +
      encodeURIComponent(code.toLowerCase()));
    var best = "", bestRank = null;
    if (data && typeof data === "object") {
      var sources = data.videoSources || [];
      for (var i = 0; i < sources.length; i++) {
        var vs = sources[i];
        if (!vs || !vs.url) continue;
        var typ = String(vs.type || "").toLowerCase();
        var m = /^(.+?)_(240|480|720|1080)p$/.exec(typ);
        var version, tier;
        if (m) { version = m[1]; tier = parseInt(m[2], 10); }
        else if (/_4k$/.test(typ)) {
          version = typ.substring(0, typ.length - 3); tier = 2160;
        } else continue;
        var vrank = version.indexOf("uc-") === 0 ? 0
          : version === "raw" ? 1 : version === "cn" ? 2 : 3;
        var ti = TIER_ORDER.indexOf(tier);
        var rank = (ti < 0 ? 99 : ti) * 10 + vrank;
        if (bestRank === null || rank < bestRank) {
          bestRank = rank;
          best = absUrl(vs.url);
        }
      }
      if (!best && data.previewVideoUrl) best = absUrl(data.previewVideoUrl);
    }
    if (best && !/\.mp4(?:[?#]|$)/i.test(best)) best = m3u8Suffix(best);
    return playResult(best);
  }
  if (raw.indexOf("magnet|") === 0) {
    return playResult(decodeURIComponent(raw.substring(7)));
  }
  if (raw.indexOf("proxy|") === 0) {
    var target = m3u8Suffix(decodeURIComponent(raw.substring(6)));
    return playResult(proxyUrl(target) || target);
  }
  if (raw.indexOf("play|") === 0) raw = raw.substring(5);
  var url = decodeURIComponent(raw);
  if (url && !/\.mp4(?:[?#]|$)/i.test(url)) url = m3u8Suffix(url);
  return playResult(url);
}

/* 宿主本地 proxy：回源带浏览器 UA+Referer，playlist 改写
   子列表/key/分片地址再经 proxy（不带 siteKey），分片以
   base64 返回。返回 [code, contentType, content, headersJson, b64Flag] */
function proxy(params) {
  try {
    var target = params && params.url ? String(params.url) : "";
    if (!/^https?:\/\//.test(target)) {
      return [404, "text/plain", "bad url"];
    }
    var headers = { "User-Agent": UA, "Referer": state.host + "/" };
    if (params && params.header) {
      try {
        var hdr = typeof params.header === "string"
          ? JSON.parse(params.header) : params.header;
        var range = hdr && (hdr.Range || hdr.range);
        if (range) headers.Range = String(range);
      } catch (e) {}
    }
    var resp = rawReq(target, {
      method: "get", headers: headers, timeout: TIMEOUT_MS, buffer: 2
    });
    var code = respCode(resp);
    if (code !== 200 && code !== 206) {
      return [code || 502, "text/plain", "proxy error"];
    }
    var content = resp.content;
    var b64 = "";
    if (typeof content === "string") {
      b64 = content.indexOf("base64,") >= 0
        ? content.split("base64,")[1] : content;
    }
    // playlist 判定：base64 头对应 #EXTM3U
    var isPlaylist = b64.indexOf("I0VYVE0zVQ") === 0 ||
      /\.m3u8(?:[?#]|$)/i.test(target);
    var ctype = "";
    var rh = resp.headers || {};
    for (var k in rh) {
      if (Object.prototype.hasOwnProperty.call(rh, k) &&
          String(k).toLowerCase() === "content-type") {
        ctype = String(rh[k]).split(";")[0];
      }
    }
    if (isPlaylist && code === 200) {
      var text = b64DecodeText(b64);
      if (text.indexOf("#EXTM3U") === 0) {
        var out = [];
        text.split(/\r?\n/).forEach(function (line) {
          var s = line.replace(/^\s+|\s+$/g, "");
          if (!s) return;
          if (s.charAt(0) === "#") {
            out.push(line.replace(/URI="([^"]+)"/g, function (_, u) {
              var abs = urlJoin(target, u);
              return 'URI="' + (proxyUrl(abs) || abs) + '"';
            }));
          } else {
            var abs2 = urlJoin(target, s);
            out.push(proxyUrl(abs2) || abs2);
          }
        });
        return [200, "application/vnd.apple.mpegurl",
          out.join("\n") + "\n",
          JSON.stringify({ "Cache-Control": "no-cache" }), 0];
      }
    }
    return [code, ctype || "application/octet-stream", b64,
      JSON.stringify(code === 206
        ? { "Accept-Ranges": "bytes" } : {}), 1];
  } catch (e) {
    return [502, "text/plain", "proxy error: " + e];
  }
}

function urlJoin(base, rel) {
  if (/^https?:\/\//.test(rel)) return rel;
  if (rel.indexOf("//") === 0) return "https:" + rel;
  var m = /^(https?:\/\/[^\/]+)(\/[^?#]*)?/.exec(base);
  if (!m) return rel;
  if (rel.charAt(0) === "/") return m[1] + rel;
  var path = m[2] || "/";
  var dir = path.substring(0, path.lastIndexOf("/") + 1);
  // 处理 ../ 与 ./
  var parts = (dir + rel).split("/");
  var stack = [];
  parts.forEach(function (p) {
    if (p === "..") stack.pop();
    else if (p !== ".") stack.push(p);
  });
  return m[1] + stack.join("/");
}

function b64DecodeText(b64) {
  var chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz" +
    "0123456789+/";
  var bytes = [], buf = 0, bits = 0;
  var s = String(b64 || "").replace(/[^A-Za-z0-9+/=]/g, "");
  for (var i = 0; i < s.length; i++) {
    var ch = s.charAt(i);
    if (ch === "=") break;
    var v = chars.indexOf(ch);
    if (v < 0) continue;
    buf = (buf << 6) | v;
    bits += 6;
    if (bits >= 8) {
      bits -= 8;
      bytes.push((buf >> bits) & 0xFF);
    }
  }
  // UTF-8 解码
  var out = "", j = 0;
  while (j < bytes.length) {
    var b = bytes[j];
    if (b < 0x80) { out += String.fromCharCode(b); j += 1; }
    else if (b >= 0xC2 && b < 0xE0 && j + 1 < bytes.length) {
      out += String.fromCharCode(((b & 0x1F) << 6) | (bytes[j + 1] & 0x3F));
      j += 2;
    } else if (b >= 0xE0 && b < 0xF0 && j + 2 < bytes.length) {
      out += String.fromCharCode(((b & 0x0F) << 12) |
        ((bytes[j + 1] & 0x3F) << 6) | (bytes[j + 2] & 0x3F));
      j += 3;
    } else if (b >= 0xF0 && j + 3 < bytes.length) {
      var cp = ((b & 0x07) << 18) | ((bytes[j + 1] & 0x3F) << 12) |
        ((bytes[j + 2] & 0x3F) << 6) | (bytes[j + 3] & 0x3F);
      cp -= 0x10000;
      out += String.fromCharCode(0xD800 + (cp >> 10),
        0xDC00 + (cp & 0x3FF));
      j += 4;
    } else { out += "�"; j += 1; }
  }
  return out;
}

function isVideo(url) {
  var low = String(url || "").toLowerCase();
  return low.indexOf(".m3u8") >= 0 || low.indexOf(".mp4") >= 0 ||
    low.indexOf(".m4s") >= 0 || low.indexOf(".ts") >= 0 ||
    low.indexOf("type=play") >= 0;
}

function sniffer() { return false; }

export default {
  init: init,
  home: home,
  homeVod: homeVod,
  category: category,
  detail: detail,
  search: search,
  play: play,
  proxy: proxy,
  isVideo: isVideo,
  sniffer: sniffer
};
