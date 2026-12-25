# -*- coding: utf-8 -*-
# OPPADRAMA v32 - Vidara POST API + Abyss API + Robust Fallback
import re
import os
import time
import json
import base64
import html as htmlmod
import datetime
import threading
import hashlib
import traceback
import requests
from urllib.parse import urlparse, urljoin, quote, unquote, urlencode
from bs4 import BeautifulSoup, SoupStrainer
from base.spider import Spider


# ============================================================
# CONFIG - Toggle ON/OFF
# ============================================================
ENABLE_LOG_FILE       = False
ENABLE_HTML_DUMP      = False
ENABLE_M3U8_CACHE     = True
ENABLE_DEBUG_FALLBACK = False


try:
    import cachetools
    _HAS_CACHETOOLS = True
except ImportError:
    _HAS_CACHETOOLS = False


try:
    from Crypto.Cipher import AES
    from Crypto.Util import Counter as _AESCounter
    _HAS_AES = True
except ImportError:
    try:
        from Cryptodome.Cipher import AES
        from Cryptodome.Util import Counter as _AESCounter
        _HAS_AES = True
    except ImportError:
        _HAS_AES = False


class _SimpleTTLCache:
    def __init__(self, maxsize=300, ttl=7200):
        self._data = {}
        self._maxsize = maxsize
        self._ttl = ttl
    def __contains__(self, k):
        if k in self._data:
            ts, _ = self._data[k]
            if time.time() - ts < self._ttl:
                return True
            del self._data[k]
        return False
    def __getitem__(self, k):
        return self._data[k][1]
    def __setitem__(self, k, v):
        if len(self._data) >= self._maxsize:
            oldest = min(self._data.items(), key=lambda x: x[1][0])[0]
            del self._data[oldest]
        self._data[k] = (time.time(), v)
    def get(self, k, default=None):
        return self[k] if k in self else default
    def clear(self):
        self._data.clear()


class _SimpleLRUCache:
    def __init__(self, maxsize=500):
        self._data = {}
        self._maxsize = maxsize
    def __contains__(self, k):
        return k in self._data
    def __getitem__(self, k):
        v = self._data.pop(k)
        self._data[k] = v
        return v
    def __setitem__(self, k, v):
        if k in self._data:
            self._data.pop(k)
        elif len(self._data) >= self._maxsize:
            self._data.pop(next(iter(self._data)))
        self._data[k] = v
    def get(self, k, default=None):
        return self[k] if k in self else default
    def clear(self):
        self._data.clear()


class Spider(Spider):

    LOG_FILE = '/sdcard/Download/oppadrama_log.txt'
    HTML_DUMP_DIR = '/sdcard/Download/oppadrama_html'

    def init(self, extend=""):
        self.log('===== INIT START (v32) =====')

        if ENABLE_LOG_FILE:
            try:
                with open(self.LOG_FILE, 'w', encoding='utf-8') as f:
                    f.write(f"=== OPPADRAMA Spider v32 ===\n")
                    f.write(f"Started: {datetime.datetime.now()}\n")
                    f.write(f"PyCryptodome: {'YES' if _HAS_AES else 'NO'}\n\n")
            except Exception as e:
                print(f"[OPPADRAMA] Cannot write log: {e}")

        if ENABLE_HTML_DUMP:
            try:
                os.makedirs(self.HTML_DUMP_DIR, exist_ok=True)
            except Exception:
                pass

        self.site_candidates = [
            'http://212.86.121.175',
            'https://oppa.biz',
            'https://oppadrama.biz',
        ]
        self.site = self.site_candidates[0]

        self.tmdb_host = 'https://api.themoviedb.org/3'
        self.phost = 'https://image.tmdb.org/t/p/w500'
        self.tmdb_key = os.getenv('TMDB_API_KEY', '')

        if extend:
            try:
                ext = json.loads(extend) if isinstance(extend, str) else extend
                if isinstance(ext, dict):
                    if ext.get('tmdb_key'):
                        self.tmdb_key = ext['tmdb_key']
                    if ext.get('site'):
                        self.site = ext['site'].rstrip('/')
            except Exception:
                pass

        self.ua = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                   '(KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36')

        self.site_headers = {
            'User-Agent': self.ua,
            'referer': f'{self.site}/',
            'origin': self.site,
            'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'accept-language': 'id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7',
            'cache-control': 'max-age=0',
            'sec-ch-ua': '"Chromium";v="136", "Not.A/Brand";v="99"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"Windows"',
            'sec-fetch-dest': 'document',
            'sec-fetch-mode': 'navigate',
            'sec-fetch-site': 'same-origin',
            'sec-fetch-user': '?1',
            'upgrade-insecure-requests': '1',
        }

        self.tmdb_headers = {
            'User-Agent': self.ua,
            'accept': 'application/json',
            'accept-language': 'id-ID,id;q=0.9',
        }

        self.article_strainer = SoupStrainer(
            ['article', 'div'],
            class_=['bsx', 'list-item', 'movie-item', 'post-item', 'grid-item']
        )
        self.detail_strainer = SoupStrainer(
            ['main', 'div', 'section', 'article'],
            class_=['postbody', 'content', 'main-content',
                    'movie-detail', 'series-detail', 'megavid', 'hentry']
        )
        self.episode_strainer = SoupStrainer(
            ['div', 'ul'],
            class_=['episodelist', 'episode-list', 'list-episode', 'episodes',
                    'eplister', 'epwrap', 'chapterlist', 'listupd']
        )
        self.meta_strainer = SoupStrainer(
            'meta', property=['og:title', 'og:image', 'og:description']
        )

        self.video_patterns_compiled = [
            re.compile(r'["\']file["\']\s*:\s*["\']([^"\']+\.(?:m3u8|mp4|mkv|txt)[^"\']*)["\']', re.I),
            re.compile(r'["\'](?:src|source|url|link|hls|dash)["\']\s*:\s*["\']([^"\']+\.(?:m3u8|mp4|mkv|txt)[^"\']*)["\']', re.I),
            re.compile(r'file\s*:\s*["\']([^"\']+\.(?:m3u8|mp4|mkv|txt)[^"\']*)["\']', re.I),
            re.compile(r'src\s*:\s*["\']([^"\']+\.(?:m3u8|mp4|mkv|txt)[^"\']*)["\']', re.I),
            re.compile(r'sources\s*:\s*\[\s*\{[^}]*?(?:file|src)\s*:\s*["\']([^"\']+)["\']', re.I),
            re.compile(r'(https?://[^\s"\'<>]+\.acek-cdn\.com/hls[0-9]*/[^\s"\'<>]+/master\.m3u8[^\s"\'<>]*)', re.I),
            re.compile(r'(https?://[^\s"\'<>]+\.streamlunviro\.biz/[^\s"\'<>]+/master\.txt[^\s"\'<>]*)', re.I),
            re.compile(r'(https?://[^\s"\'<>]+\.plauymito\.live/hls/[^\s"\'<>]+/master\.txt[^\s"\'<>]*)', re.I),
            re.compile(r'(https?://[^\s"\'<>]+\.trycloudflare\.com/sora/[^\s"\'<>]*)', re.I),
            re.compile(r'(/stream/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+/\d+/\d+/master\.m3u8)', re.I),
            re.compile(r'(https?://[^\s"\'<>]+/stream/[^\s"\'<>]+/master\.m3u8[^\s"\'<>]*)', re.I),
            re.compile(r'(https?://[^\s"\'<>]+\.(?:m3u8|mp4|mkv)(?:\?[^\s"\'<>]*)?)', re.I),
        ]

        self.year_patterns_compiled = [
            re.compile(r'\b(20\d{2}|19\d{2})\b'),
            re.compile(r'(?:Tahun|Year|Release|Rilis|Released)[\s:]*(\d{4})', re.I),
        ]
        self.episode_patterns_compiled = [
            re.compile(r'(?:episode|eps|ep\.|ep)\s*(\d+)', re.I),
            re.compile(r'ep\s*(\d+)', re.I),
            re.compile(r'eps\s*(\d+)', re.I),
            re.compile(r'bagian\s*(\d+)', re.I),
            re.compile(r'part\s*(\d+)', re.I),
            re.compile(r'#\s*(\d+)', re.I),
            re.compile(r'(\d+)\s*(?:end|finale)', re.I),
        ]

        if _HAS_CACHETOOLS:
            self.cache = cachetools.TTLCache(maxsize=300, ttl=7200)
            self.url_cache = cachetools.LRUCache(maxsize=500)
            self.m3u8_cache = cachetools.TTLCache(maxsize=200, ttl=600)
        else:
            self.cache = _SimpleTTLCache(maxsize=300, ttl=7200)
            self.url_cache = _SimpleLRUCache(maxsize=500)
            self.m3u8_cache = _SimpleTTLCache(maxsize=200, ttl=600)

        self.session = requests.Session()
        adapter = requests.adapters.HTTPAdapter(
            pool_connections=10, pool_maxsize=20, max_retries=1,
        )
        self.session.mount('http://', adapter)
        self.session.mount('https://', adapter)

        self.current_year = datetime.datetime.now().year

        self.server_priority = [
            'filelions', 'minochinos', 'callistanise', 'earnvids',
            'playmate', 'plauymito',
            'hydrax', 'abyssplayer',
            'vidhide', 'vidhidepro',
            'vidara', 'streamhg',
        ]

        self._detect_working_site()
        self.log('===== INIT DONE (v32) =====')

    def _detect_working_site(self):
        self.log('[detect] Testing candidates in priority order...')
        for cand in self.site_candidates:
            try:
                t0 = time.time()
                r = self.session.get(cand, headers=self.site_headers,
                                     timeout=4, allow_redirects=True)
                elapsed = time.time() - t0
                if r.status_code == 200 and len(r.content) > 5000:
                    self.site = cand
                    self.site_headers['referer'] = f'{self.site}/'
                    self.site_headers['origin'] = self.site
                    self.log(f'[detect] ✓ SELECTED: {self.site} ({elapsed:.2f}s)')
                    return
                else:
                    self.log(f'[detect] {cand} -> HTTP {r.status_code} len={len(r.content)}')
            except Exception as e:
                self.log(f'[detect] {cand} -> FAIL: {e}')
        self.log('[detect] ⚠ no site responded, using default')

    def getName(self):
        return "OPPADRAMA"

    def isVideoFormat(self, url):
        exts = ['.m3u8', '.mp4', '.mkv', '.avi', '.mov', '.flv', '.webm', '.txt']
        return any(ext in (url or '').lower() for ext in exts)

    def manualVideoCheck(self):
        return True

    def destroy(self):
        try:
            if hasattr(self, 'session'):
                self.session.close()
            for c in ['cache', 'url_cache', 'm3u8_cache']:
                if hasattr(self, c):
                    getattr(self, c).clear()
        except Exception:
            pass

    def fetch(self, url, headers=None, params=None, timeout=10, retry=1, stream=False):
        headers = headers or self.site_headers
        if params:
            sep = '&' if '?' in url else '?'
            url = f"{url}{sep}{urlencode(params)}"
        referer = headers.get('Referer') or headers.get('referer') or ''
        cache_key = f"fetch|{url}|{referer}"
        if not stream and cache_key in self.url_cache:
            return self.url_cache[cache_key]
        last_exc = None
        for attempt in range(retry + 1):
            try:
                if attempt > 0:
                    time.sleep(0.2 * attempt)
                t0 = time.time()
                response = self.session.get(
                    url, headers=headers, timeout=timeout,
                    stream=stream, allow_redirects=True,
                )
                elapsed = time.time() - t0
                response.raise_for_status()
                self.log(f'[fetch {response.status_code}] {elapsed:.2f}s len={len(response.content)} {url[:90]}')
                if not stream and len(response.content) < 500_000:
                    try:
                        self.url_cache[cache_key] = response
                    except Exception:
                        pass
                return response
            except requests.exceptions.Timeout as e:
                last_exc = e
                self.log(f'[fetch TIMEOUT {attempt+1}/{retry+1}] {url[:90]}')
            except requests.exceptions.RequestException as e:
                last_exc = e
                self.log(f'[fetch ERR {attempt+1}/{retry+1}] {e}')
        if last_exc:
            raise last_exc

    def _dump_html(self, filename, content):
        if not ENABLE_HTML_DUMP:
            return
        try:
            os.makedirs(self.HTML_DUMP_DIR, exist_ok=True)
            path = os.path.join(self.HTML_DUMP_DIR, filename)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(content)
        except Exception:
            pass

    def _cache_set(self, key, value):
        if ENABLE_M3U8_CACHE:
            try:
                self.m3u8_cache[key] = value
            except Exception:
                pass

    def _cache_get(self, key):
        if not ENABLE_M3U8_CACHE:
            return None
        try:
            if key in self.m3u8_cache:
                return self.m3u8_cache[key]
        except Exception:
            pass
        return None

    # ============================================================
    # PAGINATION HELPER
    # ============================================================
    def _detect_has_next(self, soup, raw_html, current_pg):
        try:
            if soup.find('a', class_=['next', 'nextpostslink', 'page-numbers next']):
                return True
            if re.search(r'<link[^>]+rel=["\']next["\']', raw_html or '', re.I):
                return True
            if re.search(r'<a[^>]+rel=["\']next["\']', raw_html or '', re.I):
                return True
            next_pg = current_pg + 1
            if re.search(rf'href=["\'][^"\']*?/page/{next_pg}/', raw_html or '', re.I):
                return True
            pag = soup.find(class_='pagination')
            if pag:
                if pag.find('a', class_='next') or '&raquo;' in str(pag) or '›' in str(pag):
                    return True
            return False
        except Exception:
            return False

    # ============================================================
    # HOME
    # ============================================================
    def homeContent(self, filter):
        try:
            classes = [
                {'type_name': 'Ongoing', 'type_id': 'ongoing'},
                {'type_name': 'Completed', 'type_id': 'completed'},
                {'type_name': 'Drama Korea', 'type_id': 'drama-korea'},
                {'type_name': 'Drama China', 'type_id': 'drama-china'},
                {'type_name': 'Drama Thailand', 'type_id': 'drama-thailand'},
                {'type_name': 'Drama Jepang', 'type_id': 'drama-jepang'},
                {'type_name': 'Drama Taiwan', 'type_id': 'drama-taiwan'},
                {'type_name': 'Drama Filipina', 'type_id': 'drama-filipina'},
                {'type_name': 'Series Barat', 'type_id': 'series-barat'},
                {'type_name': 'Netflix', 'type_id': 'netflix'},
                {'type_name': 'Film Korea', 'type_id': 'film-korea'},
                {'type_name': 'Film China', 'type_id': 'film-china'},
                {'type_name': 'Film Hong Kong', 'type_id': 'film-hongkong'},
                {'type_name': 'Film Thailand', 'type_id': 'film-thailand'},
                {'type_name': 'Film Jepang', 'type_id': 'film-jepang'},
                {'type_name': 'Film Taiwan', 'type_id': 'film-taiwan'},
                {'type_name': 'Film Filipina', 'type_id': 'film-filipina'},
                {'type_name': 'Film India', 'type_id': 'film-india'},
                {'type_name': 'Film Barat', 'type_id': 'film-barat'},
                {'type_name': 'Variety Show', 'type_id': 'variety-show'},
                {'type_name': 'Animasi', 'type_id': 'animasi'},
                {'type_name': 'Jadwal', 'type_id': 'jadwal'},
                {'type_name': 'Bookmark', 'type_id': 'bookmark'},
                {'type_name': 'Terbaru', 'type_id': 'terbaru'},
                {'type_name': 'Populer', 'type_id': 'populer'},
                {'type_name': 'Series', 'type_id': 'series'},
                {'type_name': 'Movie', 'type_id': 'movie'},
                {'type_name': 'Anime', 'type_id': 'anime'},
            ]
            return {'class': classes, 'filters': {}}
        except Exception as e:
            self.log(f'[home] ERROR: {e}')
            return {'class': [], 'filters': {}}

    def homeVideoContent(self):
        try:
            response = self.fetch(self.site + '/', timeout=8)
            soup = BeautifulSoup(response.text, 'html.parser',
                                 parse_only=self.article_strainer)
            items, seen = [], set()
            for article in soup.find_all(['article', 'div'], limit=60):
                item = self._parse_article_fast(article)
                if item and item['vod_id'] not in seen:
                    seen.add(item['vod_id'])
                    if item.get('vod_year'):
                        item['vod_year'] = self._validate_year(item['vod_year'])
                    else:
                        item['vod_year'] = str(self.current_year - 1)
                    items.append(item)
                    if len(items) >= 40:
                        break
            if items:
                return {
                    'list': items,
                    'page': 1,
                    'pagecount': 1,
                    'limit': 40,
                    'total': len(items),
                }
        except Exception as e:
            self.log(f'[homeVideo] ERROR: {e}')
        try:
            result = self.categoryContent('terbaru', 1, False, {})
            return {
                'list': result.get('list', [])[:30],
                'page': 1,
                'pagecount': 1,
                'limit': 40,
                'total': len(result.get('list', [])),
            }
        except Exception:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 40, 'total': 0}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            category_map = {
                'ongoing': '/series/?status=Ongoing&type=&order=update',
                'completed': '/series/?status=Completed&type=Drama&order=update',
                'drama-korea': '/series/?country%5B%5D=south-korea&status=&type=Drama&order=update',
                'drama-china': '/series/?country%5B%5D=china&type=Drama&order=update',
                'drama-thailand': '/series/?country%5B%5D=thailand&status=&type=Drama&order=update',
                'drama-jepang': '/series/?country%5B%5D=japan&type=Drama&order=update',
                'drama-taiwan': '/series/?country%5B%5D=taiwan&status=&type=Drama&order=update',
                'drama-filipina': '/series/?country%5B%5D=philippines&type=Drama&order=update',
                'series-barat': '/series/?country%5B%5D=usa&type=Drama&order=update',
                'netflix': '/network/netflix/',
                'film-korea': '/series/?country%5B%5D=south-korea&status=&type=Movie&order=update',
                'film-china': '/series/?country%5B%5D=china&type=Movie&order=update',
                'film-hongkong': '/series/?country%5B%5D=hong-kong&type=Movie&order=update',
                'film-thailand': '/series/?country%5B%5D=thailand&status=&type=Movie&order=update',
                'film-jepang': '/series/?country%5B%5D=japan&type=Movie&order=update',
                'film-taiwan': '/series/?country%5B%5D=taiwan&status=&type=Movie&order=update',
                'film-filipina': '/series/?country%5B%5D=philippines&type=Movie&order=update',
                'film-india': '/series/?country%5B%5D=india&type=Movie&order=update',
                'film-barat': '/series/?country%5B%5D=united-states&status=&type=Movie&order=update',
                'variety-show': '/series/?type=TV+Show&order=update',
                'animasi': '/series/?page=1&genre%5B0%5D=animation&type=&order=update',
                'jadwal': '/jadwal/',
                'bookmark': '/bookmark/',
                'terbaru': f'/release-year/{self.current_year}/',
                'populer': '/imdb/?imdb=7.5-10',
                'series': '/series/?status=&type=Drama&order=update',
                'movie': '/series/?type=Movie&order=update',
                'anime': '/series/?genre%5B0%5D=animation&type=&order=update',
            }
            base_path = category_map.get(tid, '/')
            url = f"{self.site}{base_path}"
            if str(pg) != '1' and tid not in ['jadwal', 'bookmark']:
                if '?' in url:
                    url += f"&page={pg}"
                else:
                    url = url.rstrip('/') + f"/page/{pg}/"
            self.log(f'[category] {url}')
            response = self.fetch(url, timeout=10)
            soup = BeautifulSoup(response.text, 'html.parser',
                                 parse_only=self.article_strainer)
            items, seen = [], set()
            for article in soup.find_all(['article', 'div'], limit=60):
                item = self._parse_article_fast(article)
                if item and item['vod_id'] not in seen:
                    seen.add(item['vod_id'])
                    if item.get('vod_year'):
                        item['vod_year'] = self._validate_year(item['vod_year'])
                    else:
                        item['vod_year'] = str(self.current_year - 1)
                    items.append(item)
            self.log(f'[category] {len(items)} items')

            cur_pg = int(pg)
            has_next = self._detect_has_next(soup, response.text, cur_pg) if items else False

            return {
                'list': items[:40],
                'page': cur_pg,
                'pagecount': cur_pg + 1 if has_next else cur_pg,
                'limit': 40,
                'total': 0 if has_next else len(items),
            }
        except Exception as e:
            self.log(f'[category] ERROR: {e}')
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 40, 'total': 0}

    # ============================================================
    # DETAIL
    # ============================================================
    def detailContent(self, ids):
        self.log(f'===== detailContent: {ids} =====')
        try:
            path = ids[0]
            if not path or self._is_notification_link(path):
                return {'list': []}
            path = unquote(path)
            full_url = path if path.startswith('http') else (
                f"{self.site}{path}" if path.startswith('/') else f"{self.site}/{path}"
            )
            self.log(f'[detail] {full_url}')

            cache_key = f"detail|{full_url}"
            if cache_key in self.cache:
                cached = self.cache[cache_key]
                if time.time() - cached.get('_ts', 0) < 3600:
                    return cached['data']

            response = self.fetch(full_url, timeout=12)
            html = response.text
            self.log(f'[detail] HTML len={len(html)}')

            safe_name = re.sub(r'[^a-zA-Z0-9_-]', '_', path)[:80]
            self._dump_html(f'detail_{safe_name}.html', html)

            canonical = re.search(r'<link rel="canonical" href="([^"]+)"', html)
            if canonical:
                parsed = urlparse(canonical.group(1))
                if parsed.netloc and parsed.scheme == 'https':
                    detected = f"{parsed.scheme}://{parsed.netloc}"
                    if detected != self.site:
                        self.log(f'[detail] domain change: {self.site} -> {detected}')
                        self.site = detected
                        self.site_headers['referer'] = f'{self.site}/'
                        self.site_headers['origin'] = self.site
                elif parsed.netloc:
                    self.log(f'[detail] IGNORE canonical downgrade to {canonical.group(1)[:80]}')

            detail_soup = BeautifulSoup(html, 'html.parser', parse_only=self.detail_strainer)
            meta_soup = BeautifulSoup(html, 'html.parser', parse_only=self.meta_strainer)
            detail = self._parse_detail_fast(detail_soup, meta_soup)
            self.log(f'[detail] title={detail.get("title")!r}')

            episode_soup = BeautifulSoup(html, 'html.parser', parse_only=self.episode_strainer)
            episodes = self._parse_episodes_fast(episode_soup)
            self.log(f'[detail] episodes={len(episodes)}')

            mirrors = self._parse_mirrors_from_html(html)
            self.log(f'[detail] mirrors={len(mirrors)} labels={[m[0] for m in mirrors]}')

            if not mirrors and episodes:
                first_ep = episodes[0]['url']
                ep_url = first_ep if first_ep.startswith('http') else (
                    f"{self.site}{first_ep}" if first_ep.startswith('/') else f"{self.site}/{first_ep}"
                )
                self.log(f'[detail] no mirror, fetch ep: {ep_url}')
                try:
                    ep_resp = self.fetch(ep_url, timeout=12)
                    mirrors = self._parse_mirrors_from_html(ep_resp.text)
                    self.log(f'[detail] mirrors from ep: {len(mirrors)}')
                except Exception as e:
                    self.log(f'[detail] fetch ep error: {e}')

            if self.tmdb_key and detail.get('title'):
                try:
                    t = threading.Thread(target=self._fetch_tmdb_data,
                                         args=(detail['title'], detail.get('year'), detail),
                                         daemon=True)
                    t.start()
                    t.join(timeout=4)
                except Exception:
                    pass

            sorted_eps = self._sort_episodes_fast(episodes) if episodes else []
            if sorted_eps:
                all_eps_line = '#'.join(f"{ep['name']}${ep['url']}" for ep in sorted_eps[:80])
            else:
                all_eps_line = f"Play${path if path.startswith('/') else '/' + path}"

            play_from_list, play_url_list = [], []
            if mirrors:
                mirrors_sorted = sorted(mirrors, key=lambda m: self._server_priority_rank(m[0]))
                for label, _ in mirrors_sorted:
                    clean_label = (label or 'Server').strip()
                    if not clean_label:
                        clean_label = 'Server'
                    play_from_list.append(clean_label)
                    play_url_list.append(all_eps_line)
            else:
                play_from_list.append('FileLions')
                play_url_list.append(all_eps_line)

            play_from = '$$$'.join(play_from_list)
            play_url = '$$$'.join(play_url_list)
            self.log(f'[detail] Final play_from: {play_from}')

            remarks = detail.get('remarks', '')
            if episodes:
                remarks = f"{len(episodes)} Episode | {remarks}"

            vod_name = detail.get('title') or 'OPPADRAMA'

            result = {'list': [{
                'vod_id': path,
                'vod_name': vod_name,
                'vod_pic': detail.get('pic', ''),
                'vod_year': detail.get('year', str(self.current_year - 1)),
                'vod_area': detail.get('area', ''),
                'vod_remarks': remarks,
                'vod_content': detail.get('content', ''),
                'vod_play_from': play_from,
                'vod_play_url': play_url,
            }]}

            try:
                self.cache[cache_key] = {'data': result, '_ts': time.time()}
            except Exception:
                pass

            return result
        except Exception as e:
            self.log(f'[detail] ERROR: {e}')
            self.log(traceback.format_exc())
            return {'list': []}

    def searchContent(self, key, quick, pg="1"):
        try:
            if not key or len(key) < 2:
                return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 40, 'total': 0}

            cur_pg = int(pg)
            if cur_pg <= 1:
                search_url = f"{self.site}/?s={quote(key)}"
            else:
                search_url = f"{self.site}/page/{cur_pg}/?s={quote(key)}"

            self.log(f'[search] {search_url}')
            response = self.fetch(search_url, timeout=10)
            html = response.text

            self._dump_html(f'search_{quote(key)[:40]}.html', html)

            soup = BeautifulSoup(html, 'html.parser',
                                 parse_only=self.article_strainer)
            items, seen = [], set()
            for article in soup.find_all(['article', 'div'], limit=50):
                item = self._parse_article_fast(article)
                if item and item['vod_id'] not in seen:
                    seen.add(item['vod_id'])
                    if item.get('vod_year'):
                        item['vod_year'] = self._validate_year(item['vod_year'])
                    items.append(item)
            self.log(f'[search] {len(items)} items')

            has_next = self._detect_has_next(soup, html, cur_pg) if items else False

            return {
                'list': items[:40],
                'page': cur_pg,
                'pagecount': cur_pg + 1 if has_next else cur_pg,
                'limit': 40,
                'total': 0 if has_next else len(items),
            }
        except Exception as e:
            self.log(f'[search] ERROR: {e}')
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 40, 'total': 0}

    # ============================================================
    # PLAYER
    # ============================================================
    def playerContent(self, flag, id, vipFlags):
        self.log(f'===== playerContent: flag={flag!r} id={id!r} =====')
        try:
            id = unquote(id)

            iframe_url = None
            if any(x in id for x in ['abyssplayer', 'minochinos', 'playmate',
                                      'plauymito', 'callistanise',
                                      'player.', '/embed', '/v/', '/e/',
                                      'filelions', 'vidhide',
                                      'vidara.to', 'streamhg', 'hgcloud',
                                      'filekeeper', 'buzzheavier', 'datanodes']):
                iframe_url = id if id.startswith('http') else f"https:{id}"
                self.log(f'[player] direct embed: {iframe_url}')
            else:
                ep_url = id if id.startswith('http') else (
                    f"{self.site}{id}" if id.startswith('/') else f"{self.site}/{id}"
                )
                self.log(f'[player] fetch ep: {ep_url}')
                response = self.fetch(ep_url, timeout=12)
                mirrors = self._parse_mirrors_from_html(response.text)
                self.log(f'[player] mirrors: {len(mirrors)} -> {[m[0] for m in mirrors]}')

                if not mirrors:
                    self.log('[player] no mirror, return parse=1')
                    return {'parse': 1, 'url': ep_url,
                            'header': {'User-Agent': self.ua, 'Referer': self.site}}

                target = None
                want = (flag or '').strip().lower()
                if want and want not in ('default', 'semua episode', ''):
                    for label, url in mirrors:
                        lbl_low = label.lower()
                        if want == lbl_low or want in lbl_low or lbl_low in want:
                            target = (label, url)
                            self.log(f'[player] ✓ matched flag: {target[0]}')
                            break

                if not target:
                    mirrors_sorted = sorted(mirrors, key=lambda m: self._server_priority_rank(m[0]))
                    target = mirrors_sorted[0]
                    self.log(f'[player] ⚠ flag {flag!r} not in {[m[0] for m in mirrors]}, fallback to {target[0]}')

                iframe_url = target[1]
                self._mirrors_fallback = mirrors

            parsed = urlparse(iframe_url)
            origin = f"{parsed.scheme}://{parsed.netloc}"
            host = parsed.netloc.lower()

            video_url = None
            tried = []

            video_url = self._resolve_by_host(iframe_url, host, origin, tried)

            if not video_url and hasattr(self, '_mirrors_fallback'):
                mirrors_list = getattr(self, '_mirrors_fallback', [])
                for label, murl in sorted(mirrors_list, key=lambda m: self._server_priority_rank(m[0])):
                    if murl == iframe_url:
                        continue
                    self.log(f'[player] fallback try mirror: {label} -> {murl[:100]}')
                    mhost = urlparse(murl).netloc.lower()
                    origin = f"{urlparse(murl).scheme}://{urlparse(murl).netloc}"
                    video_url = self._resolve_by_host(murl, mhost, origin, tried)
                    if video_url:
                        self.log(f'[player] ✓✓ mirror fallback success: {label}')
                        iframe_url = murl
                        break

            if video_url:
                return self._build_video_response(video_url, iframe_url, origin)

            self.log(f'[player] ALL FAILED (tried: {tried}). Fallback embed.')
            return {
                'parse': 1,
                'url': iframe_url,
                'header': {
                    'User-Agent': self.ua,
                    'Referer': self.site + '/',
                    'Origin': origin,
                    'Accept': 'text/html,application/xhtml+xml,*/*',
                }
            }
        except Exception as e:
            self.log(f'[player] ERROR: {e}')
            self.log(traceback.format_exc())
            fallback = id if id.startswith('http') else f"{self.site}{id}"
            return {'parse': 1, 'url': fallback, 'header': {'User-Agent': self.ua}}

    def _resolve_by_host(self, iframe_url, host, origin, tried):
        video_url = None
        if 'vidara' in host:
            tried.append('vidara')
            self.log('[player] trying VIDARA')
            video_url = self._resolve_vidara(iframe_url)

        if not video_url and ('minochinos' in host or 'filelions' in host or 'callistanise' in host or 'earnvids' in host):
            tried.append('filelions')
            self.log('[player] trying FILELIONS')
            video_url = self._resolve_filelions(iframe_url)

        if not video_url and ('playmate' in host or 'plauymito' in host):
            tried.append('playmate')
            self.log('[player] trying PLAYMATE')
            video_url = self._resolve_playmate(iframe_url)

        if not video_url and ('abyssplayer' in host or 'hydrax' in host):
            tried.append('abyss')
            self.log('[player] trying ABYSSPLAYER')
            video_url = self._resolve_abyssplayer(iframe_url)

        if not video_url and 'vidhide' in host:
            tried.append('vidhide')
            self.log('[player] trying VIDHIDE')
            video_url = self._resolve_vidhide(iframe_url)

        if not video_url and ('streamhg' in host or 'hgcloud' in host):
            tried.append('streamhg-generic')
            self.log('[player] trying STREAMHG-generic')
            r = self._resolve_generic(iframe_url, origin)
            if r and r.get('parse') == 0:
                return r.get('url')

        if not video_url:
            tried.append('generic')
            self.log('[player] trying GENERIC')
            r = self._resolve_generic(iframe_url, origin)
            if r and r.get('parse') == 0:
                return r.get('url')

        return video_url

    def _build_video_response(self, video_url, referer, origin=None):
        if video_url.startswith('//'):
            video_url = 'https:' + video_url
        if not video_url.startswith('http'):
            video_url = urljoin(referer, video_url)
        self.log(f'[player] >>> VIDEO OK: {video_url[:150]}')
        hdr = {
            'User-Agent': self.ua,
            'Referer': referer,
            'Accept': '*/*',
        }
        if origin:
            hdr['Origin'] = origin
        return {'parse': 0, 'url': video_url, 'header': hdr}

    def _resolve_generic(self, iframe_url, origin):
        iframe_html = ''
        for idx, hdr in enumerate([
            {'User-Agent': self.ua, 'Referer': iframe_url, 'Accept': '*/*'},
            {'User-Agent': self.ua, 'Accept': '*/*'},
        ]):
            try:
                r = self.fetch(iframe_url, headers=hdr, timeout=12, retry=0)
                iframe_html = r.text
                if len(iframe_html) > 200:
                    break
            except Exception as e:
                self.log(f'[generic] fetch #{idx+1} err: {e}')

        if not iframe_html:
            return None

        v = self._find_video_fast(iframe_html)
        if v:
            return self._build_video_response(v, iframe_url, origin)

        m = re.search(r'eval\(function\(p,a,c,k,e,[dr]\)\{.*?\}\((.+?)\)\)', iframe_html, re.S)
        if m:
            unpacked = self._unpack_js(m.group(0))
            v = self._find_video_fast(unpacked)
            if v:
                return self._build_video_response(v, iframe_url, origin)

        return None

    # ============================================================
    # VIDARA RESOLVER (v32: POST API)
    # ============================================================
    def _resolve_vidara(self, url):
        try:
            cache_key = f'vidara|{url}'
            cached = self._cache_get(cache_key)
            if cached:
                self.log(f'[vidara] CACHE: {cached[:100]}')
                return cached

            m = re.search(r'/(?:e|v|d)/([A-Za-z0-9]+)', url)
            if not m:
                self.log(f'[vidara] no vid_id in URL: {url}')
                return None
            vid_id = m.group(1)
            self.log(f'[vidara] vid_id={vid_id}')

            host = f"{urlparse(url).scheme}://{urlparse(url).netloc}"

            # Vidara API requires POST with JSON
            api_url = f'{host}/api/stream'
            
            # Device and codecs payload (mimic browser)
            payload = {
                'filecode': vid_id,
                'device': 'web',  # or 'android'
                'codecs': ['av1', 'h265']  # Try highest quality codecs
            }

            self.log(f'[vidara] POST {api_url} payload={payload}')
            
            try:
                r = self.session.post(
                    api_url,
                    headers={
                        'User-Agent': self.ua,
                        'Referer': url,
                        'Origin': host,
                        'Content-Type': 'application/json',
                        'Accept': 'application/json, text/plain, */*',
                        'X-Requested-With': 'XMLHttpRequest',
                    },
                    json=payload,
                    timeout=10,
                    allow_redirects=True,
                )
                self.log(f'[vidara] API POST -> {r.status_code} len={len(r.content)}')

                if r.status_code == 200:
                    try:
                        data = r.json()
                        # Check for streaming_url
                        if isinstance(data, dict):
                            stream_url = data.get('streaming_url')
                            if stream_url:
                                self.log(f'[vidara] ✓ streaming_url: {stream_url[:150]}')
                                self._cache_set(cache_key, stream_url)
                                return stream_url

                            # Fallback: check other keys
                            v = self._deep_find_url(data, ['url', 'file', 'src', 'hls', 'm3u8', 'source', 'link'])
                            if v:
                                self.log(f'[vidara] ✓ JSON deep: {v[:150]}')
                                self._cache_set(cache_key, v)
                                return v
                    except Exception as e:
                        self.log(f'[vidara] JSON parse err: {e}')
                        v = self._find_video_fast(r.text)
                        if v:
                            self.log(f'[vidara] ✓ TEXT fallback: {v[:150]}')
                            self._cache_set(cache_key, v)
                            return v
            except Exception as e:
                self.log(f'[vidara] POST API err: {e}')

            self.log('[vidara] ALL STRATEGIES FAILED')
        except Exception as e:
            self.log(f'[vidara] err: {e}')
            self.log(traceback.format_exc())
        return None

    # ============================================================
    # ABYSS / HYDRAX RESOLVER (v32: Use lite.bundle.js API)
    # ============================================================
    def _resolve_abyssplayer(self, url):
        try:
            cache_key = f'abyss|{url}'
            cached = self._cache_get(cache_key)
            if cached:
                self.log(f'[abyss] CACHE: {cached[:100]}')
                return cached

            r = self.fetch(url, headers={
                'User-Agent': self.ua,
                'Referer': self.site + '/',
                'Origin': f"{urlparse(url).scheme}://{urlparse(url).netloc}",
                'Accept': 'text/html,application/xhtml+xml,*/*',
            }, timeout=12)
            html = r.text
            self.log(f'[abyss] len={len(html)}')

            self._dump_html('abyss.html', html)

            # Extract slug from config
            # Example: <script>const datas = "eyJzbHVnIjoiSjg4eEhTX253IiwibWQ1X2lkIjozMDIzMjUyNiwidXNlcl9pZCI6MjI1OTU5LCJtZWRpYSI6ImxyNvIo9UBcdTAwMTKWmd1+...
            m = re.search(r'const\s+datas\s*=\s*["\']([A-Za-z0-9+/=]+)["\']', html)
            if not m:
                self.log('[abyss] datas not found')
                return None

            b64 = m.group(1)
            padded = b64 + '=' * (-len(b64) % 4)
            try:
                raw_bytes = base64.b64decode(padded)
                decoded = raw_bytes.decode('latin-1')
            except Exception as e:
                self.log(f'[abyss] b64 decode err: {e}')
                return None

            try:
                config = json.loads(decoded)
            except Exception as e:
                self.log(f'[abyss] JSON parse err: {e}')
                return None

            slug = config.get('slug')
            self.log(f'[abyss] slug={slug}')

            if not slug:
                return None

            # Use lite.bundle.js to resolve slug to m3u8
            # This script mimics the endpoint used by abyss player
            lite_js_url = 'https://iamcdn.net/player-v2/lite.bundle.js'
            
            # According to Abyss code, it fetches from this endpoint
            # We can guess the API endpoint they use. 
            # The code does: window.SoTrym(JSON.parse(atob(datas)))
            # SoTrym is defined in lite.bundle.js. 
            # However, easier to try the known API patterns first.
            
            # Try common Abyss/Hydrax endpoints
            base_hosts = ['https://abyssplayer.com', 'https://abyss.to', 'https://hydrax.to']
            endpoints = [
                f'/api/v1/video/{slug}',
                f'/api/source/{slug}',
                f'/api/embed/{slug}',
                f'/api/info/{slug}',
                f'/api/stream/{slug}',
                f'/api/play/{slug}',
            ]

            for host in base_hosts:
                for ep in endpoints:
                    try:
                        api_url = host + ep
                        r = self.session.get(api_url, headers={
                            'User-Agent': self.ua,
                            'Referer': host + '/',
                            'Accept': 'application/json, text/plain, */*',
                            'X-Requested-With': 'XMLHttpRequest',
                        }, timeout=5, allow_redirects=True)

                        if r.status_code == 200 and len(r.content) > 20:
                            self.log(f'[abyss] API {api_url} -> 200 len={len(r.content)}')
                            try:
                                data = r.json()
                                v = self._deep_find_url(data, ['url', 'file', 'src', 'hls', 'm3u8', 'source'])
                                if v:
                                    self.log(f'[abyss] ✓ API-JSON: {v[:150]}')
                                    self._cache_set(cache_key, v)
                                    return v
                            except Exception:
                                v = self._find_video_fast(r.text)
                                if v:
                                    self.log(f'[abyss] ✓ API-TEXT: {v[:150]}')
                                    self._cache_set(cache_key, v)
                                    return v
                    except Exception:
                        pass

            self.log('[abyss] ALL API STRATEGIES FAILED')
        except Exception as e:
            self.log(f'[abyss] err: {e}')
            self.log(traceback.format_exc())
        return None

    # ============================================================
    # PLAYMATE RESOLVER
    # ============================================================
    def _resolve_playmate(self, url):
        try:
            cache_key = f'playmate|{url}'
            cached = self._cache_get(cache_key)
            if cached:
                self.log(f'[playmate] CACHE: {cached[:100]}')
                return cached

            r = self.fetch(url, headers={
                'User-Agent': self.ua,
                'Referer': self.site + '/',
                'Origin': f"{urlparse(url).scheme}://{urlparse(url).netloc}",
                'Accept': 'text/html,application/xhtml+xml,*/*',
            }, timeout=12)
            html = r.text
            self.log(f'[playmate] len={len(html)} url={url}')

            self._dump_html('playmate.html', html)

            base_host = f"{urlparse(url).scheme}://{urlparse(url).netloc}"

            for pat in [
                r'(https?://[^\s"\'<>]+\.plauymito\.live/hls/[A-Za-z0-9_-]+/master\.txt)',
                r'(https?://[^\s"\'<>]+\.plauymito\.live/hls/[A-Za-z0-9_-]+/[^\s"\'<>]+\.txt)',
                r'(https?://[^\s"\'<>]+/hls/[A-Za-z0-9_-]+/master\.(?:txt|m3u8))',
                r'["\']file["\']\s*:\s*["\']([^"\']+\.(?:m3u8|txt))["\']',
            ]:
                for m in re.finditer(pat, html, re.I):
                    v = m.group(1)
                    if '/thumbnail/' in v.lower():
                        continue
                    if v.lower().endswith(('.jpg', '.jpeg', '.png')):
                        continue
                    self.log(f'[playmate] ✓ DIRECT: {v[:120]}')
                    self._cache_set(cache_key, v)
                    return v

            video_hash = None
            m = re.search(r'/embed/([A-Za-z0-9]+)', url)
            if m:
                video_hash = m.group(1)
                self.log(f'[playmate] video_hash={video_hash}')

            if video_hash:
                api_url = f'{base_host}/api/s'
                for device in ['web', 'mobile', 'android']:
                    try:
                        self.log(f'[playmate] POST {api_url} c={video_hash} d={device}')
                        api_resp = self.session.post(
                            api_url,
                            headers={
                                'User-Agent': self.ua,
                                'Referer': url,
                                'Origin': base_host,
                                'Content-Type': 'application/json',
                                'Accept': 'application/json, text/plain, */*',
                                'X-Requested-With': 'XMLHttpRequest',
                            },
                            json={'c': video_hash, 'd': device},
                            timeout=12,
                            allow_redirects=True,
                        )
                        self.log(f'[playmate] API {api_resp.status_code} len={len(api_resp.content)}')

                        try:
                            data = api_resp.json()
                            if isinstance(data, dict):
                                stream_url = data.get('sx')
                                if stream_url:
                                    self.log(f'[playmate] ✓ sx: {stream_url[:150]}')
                                    self._cache_set(cache_key, stream_url)
                                    return stream_url

                                for k, v in data.items():
                                    if isinstance(v, str) and ('.m3u8' in v or '.txt' in v or '/hls/' in v):
                                        self.log(f'[playmate] ✓ {k}: {v[:150]}')
                                        self._cache_set(cache_key, v)
                                        return v
                        except Exception as e:
                            self.log(f'[playmate] JSON err: {e}')
                    except Exception as e:
                        self.log(f'[playmate] API {device} err: {e}')

            self.log('[playmate] ALL STRATEGIES FAILED')
        except Exception as e:
            self.log(f'[playmate] err: {e}')
            self.log(traceback.format_exc())
        return None

    def _deep_find_url(self, obj, keys, depth=0):
        if depth > 6:
            return None
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k.lower() in keys and isinstance(v, str):
                    if '.m3u8' in v or '.txt' in v or '/hls/' in v or v.startswith('http'):
                        if '/thumbnail/' not in v:
                            return v
                r = self._deep_find_url(v, keys, depth + 1)
                if r:
                    return r
        elif isinstance(obj, list):
            for item in obj:
                r = self._deep_find_url(item, keys, depth + 1)
                if r:
                    return r
        return None

    # ============================================================
    # FILELIONS RESOLVER
    # ============================================================
    def _resolve_filelions(self, url):
        try:
            cache_key = f'filelions|{url}'
            cached = self._cache_get(cache_key)
            if cached:
                self.log(f'[filelions] CACHE: {cached[:100]}')
                return cached

            url_variants = [url]
            if '/e/' in url:
                url_variants.insert(0, url.replace('/e/', '/v/'))
            if 'minochinos' in url:
                url_variants.append(url.replace('minochinos.com', 'callistanise.com'))
            if 'filelions' in url:
                url_variants.append(url.replace('filelions.', 'callistanise.'))

            seen = set()
            for try_url in url_variants:
                if try_url in seen:
                    continue
                seen.add(try_url)
                self.log(f'[filelions] try: {try_url}')

                try:
                    r = self.fetch(try_url, headers={
                        'User-Agent': self.ua,
                        'Referer': self.site + '/',
                        'Accept': 'text/html,application/xhtml+xml,*/*',
                        'Accept-Language': 'en-US,en;q=0.9',
                    }, timeout=12, retry=1)
                    html = r.text
                    final_url = r.url
                    self.log(f'[filelions] len={len(html)} final={final_url}')

                    if len(html) < 3000:
                        self.log(f'[filelions] HTML too small, skip')
                        continue

                    v = self._find_filelions_m3u8(html)
                    if v:
                        self._cache_set(cache_key, v)
                        return v

                    self.log('[filelions] trying unpack JS...')
                    unpacked_all = self._extract_filelions_packed(html)
                    for unpacked in unpacked_all:
                        v = self._find_filelions_m3u8(unpacked)
                        if v:
                            self._cache_set(cache_key, v)
                            return v

                    for m in re.finditer(r'atob\(["\']([A-Za-z0-9+/=]+)["\']\)', html):
                        try:
                            dec = base64.b64decode(m.group(1) + '=' * (-len(m.group(1)) % 4)).decode('utf-8', 'ignore')
                            v = self._find_filelions_m3u8(dec)
                            if v:
                                self._cache_set(cache_key, v)
                                return v
                        except Exception:
                            pass

                except Exception as e:
                    self.log(f'[filelions] {try_url} err: {e}')
                    continue

        except Exception as e:
            self.log(f'[filelions] err: {e}')
        return None

    def _find_filelions_m3u8(self, text):
        if not text:
            return None
        patterns = [
            r'(https?://[^\s"\'<>]+\.acek-cdn\.com/hls[0-9]*/[^\s"\'<>]+/master\.m3u8[^\s"\'<>]*)',
            r'(https?://[^\s"\'<>]+\.streamlunviro\.biz/[^\s"\'<>]+/master\.txt[^\s"\'<>]*)',
            r'"hls[0-9]?"\s*:\s*"(https?://[^"]+/master\.(?:m3u8|txt)[^"]*)"',
            r'"(/stream/[^"]+/master\.m3u8)"',
            r'(https?://[^\s"\'<>]+/stream/[^\s"\'<>]+/master\.m3u8[^\s"\'<>]*)',
            r'"(https?://[^"]+\.m3u8[^"]*)"',
            r"'(https?://[^']+\.m3u8[^']*)'",
        ]
        for pat in patterns:
            for m in re.finditer(pat, text, re.I):
                v = m.group(1)
                if '/thumbnail/' in v.lower():
                    continue
                if v.lower().endswith(('.jpg', '.jpeg', '.png', '.gif')):
                    continue
                self.log(f'[filelions] ✓ FOUND m3u8: {v[:150]}')
                return v
        return None

    def _extract_filelions_packed(self, html):
        results = []
        pattern = r"eval\(function\(p,a,c,k,e,[dr]\)\{.*?\}\('(.*?)',(\d+),(\d+),'(.*?)'\.split\('\|'\)"

        for m in re.finditer(pattern, html, re.S):
            payload = m.group(1)
            radix = int(m.group(2))
            count = int(m.group(3))
            symtab_str = m.group(4)
            symtab = symtab_str.split('|')

            self.log(f'[filelions] packed: radix={radix} count={count} symtab={len(symtab)}')

            payload = payload.replace("\\'", "'")
            payload = payload.replace('\\\\', '\\')
            payload = payload.replace('\\n', '\n')
            payload = payload.replace('\\r', '\r')
            payload = payload.replace('\\t', '\t')

            result = []
            i = 0
            n = len(payload)
            while i < n:
                c = payload[i]
                if c.isalnum():
                    j = i
                    while j < n and payload[j].isalnum():
                        j += 1
                    token = payload[i:j]
                    try:
                        if radix <= 36:
                            idx = int(token, radix)
                        else:
                            chars = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
                            idx = 0
                            valid = True
                            for ch in token:
                                ci = chars.find(ch)
                                if ci < 0 or ci >= radix:
                                    valid = False
                                    break
                                idx = idx * radix + ci
                            if not valid:
                                idx = -1
                        if 0 <= idx < len(symtab) and symtab[idx]:
                            result.append(symtab[idx])
                        else:
                            result.append(token)
                    except (ValueError, TypeError):
                        result.append(token)
                    i = j
                else:
                    result.append(c)
                    i += 1

            unpacked = ''.join(result)
            results.append(unpacked)

        return results

    def _resolve_vidhide(self, url):
        try:
            if '/d/' in url:
                url = url.replace('/d/', '/e/')
            r = self.fetch(url, headers={
                'User-Agent': self.ua,
                'Referer': self.site + '/',
                'Accept': 'text/html,*/*',
            }, timeout=12)
            html = r.text
            self.log(f'[vidhide] len={len(html)}')

            for pat in [
                r'sources\s*:\s*\[\s*\{\s*(?:file|src)\s*:\s*["\']([^"\']+\.(?:m3u8|txt))["\']',
                r'["\']file["\']\s*:\s*["\']([^"\']+\.(?:m3u8|txt))["\']',
                r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)',
            ]:
                for m in re.finditer(pat, html, re.I):
                    v = m.group(1)
                    if '/thumbnail/' in v.lower():
                        continue
                    return v

            v = self._find_video_fast(html)
            if v and '/thumbnail/' not in v.lower():
                return v

            m = re.search(r'eval\(function\(p,a,c,k,e,[dr]\)\{.*?\}\((.+?)\)\)', html, re.S)
            if m:
                unpacked = self._unpack_js(m.group(0))
                v = self._find_video_fast(unpacked)
                if v and '/thumbnail/' not in v.lower():
                    return v
        except Exception as e:
            self.log(f'[vidhide] err: {e}')
        return None

    def _unpack_js(self, packed):
        try:
            m = re.search(r"}\('(.*)',(\d+),(\d+),'(.*?)'\.split\('\|'\)", packed, re.S)
            if not m:
                return packed
            payload = m.group(1)
            radix = int(m.group(2))
            symtab = m.group(4).split('|')

            def repl(match):
                word = match.group(0)
                try:
                    if radix <= 36:
                        idx = int(word, radix)
                    else:
                        chars = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
                        idx = 0
                        for ch in word:
                            ci = chars.find(ch)
                            if ci < 0 or ci >= radix:
                                return word
                            idx = idx * radix + ci
                    if 0 < idx < len(symtab) and symtab[idx]:
                        return symtab[idx]
                except (ValueError, TypeError):
                    pass
                return word

            payload = payload.replace("\\'", "'").replace("\\\\", "\\")
            return re.sub(r'\b\w+\b', repl, payload)
        except Exception as e:
            self.log(f'_unpack_js err: {e}')
            return packed

    def _server_priority_rank(self, label):
        lbl = (label or '').lower()
        for i, s in enumerate(self.server_priority):
            if s in lbl:
                return i
        return 999

    def localProxy(self, param):
        try:
            url = param.get('url', '')
            ref = param.get('ref', '')
            if not url:
                return [400, 'text/plain', b'missing url']
            url = unquote(url)
            ref = unquote(ref) if ref else ''

            headers = {'User-Agent': self.ua, 'Accept': '*/*'}
            if ref:
                headers['Referer'] = ref
                p = urlparse(ref)
                headers['Origin'] = f"{p.scheme}://{p.netloc}"

            r = self.session.get(url, headers=headers, timeout=20,
                                 stream=True, allow_redirects=True)
            return [200, r.headers.get('Content-Type', 'video/mp2t'), r.content]
        except Exception as e:
            return [500, 'text/plain', str(e).encode()]

    # ============================================================
    # MIRROR PARSER
    # ============================================================
    def _try_decode_b64_iframe(self, val):
        if not val or len(val) < 20:
            return None
        try:
            decoded = base64.b64decode(val + '=' * (-len(val) % 4)).decode('utf-8', 'ignore')
        except Exception:
            return None
        m = re.search(r'src\s*=\s*["\']([^"\']+)["\']', decoded, re.I)
        if not m:
            return None
        url = m.group(1).strip()
        if url.startswith('//'):
            url = 'https:' + url
        return urljoin(self.site, url)

    def _parse_mirrors_from_html(self, html):
        mirrors = []
        seen_urls = set()
        if not html:
            return mirrors

        def _add(label, url):
            if not url or url in seen_urls:
                return
            seen_urls.add(url)
            clean_label = (label or f'Server {len(mirrors)+1}').strip()
            mirrors.append((clean_label, url))

        try:
            soup = BeautifulSoup(html, 'html.parser')
        except Exception:
            return mirrors

        select = soup.find('select', class_='mirror')
        if select:
            for opt in select.find_all('option'):
                label = (opt.get_text(strip=True) or '').strip()
                val = (opt.get('value') or '').strip()
                url = self._try_decode_b64_iframe(val)
                if url:
                    _add(label, url)
            if mirrors:
                self.log(f'[mirror] select.mirror: {len(mirrors)} -> {[m[0] for m in mirrors]}')
                return mirrors

        pembed = soup.find(id='pembed')
        if pembed:
            iframe = pembed.find('iframe')
            if iframe and iframe.get('src'):
                src = iframe['src'].strip()
                if src.startswith('//'):
                    src = 'https:' + src
                _add('Default', urljoin(self.site, src))

        for sel in soup.find_all('select'):
            for opt in sel.find_all('option'):
                label = (opt.get_text(strip=True) or '').strip()
                val = (opt.get('value') or '').strip()
                url = self._try_decode_b64_iframe(val)
                if url:
                    _add(label, url)
        if mirrors:
            return mirrors

        for opt in soup.find_all('option'):
            label = (opt.get_text(strip=True) or '').strip()
            val = (opt.get('value') or '').strip()
            url = self._try_decode_b64_iframe(val)
            if url:
                _add(label, url)
        if mirrors:
            return mirrors

        for li in soup.find_all('li'):
            a = li.find('a', href=True)
            if not a:
                continue
            href = a['href']
            if any(h in href for h in ['vidhidepro', 'vidhide', 'filelions',
                                        'minochinos', 'filekeeper',
                                        'buzzheavier', 'datanodes',
                                        'vidara', 'streamhg']):
                label_txt = li.get_text(' ', strip=True)[:30] or 'Server'
                _add(label_txt, href)
        if mirrors:
            return mirrors

        for cont_id in ['pembed', 'embed_holder']:
            cont = soup.find(id=cont_id)
            if cont:
                for ifr in cont.find_all('iframe'):
                    src = (ifr.get('src') or '').strip()
                    if src and 'about:blank' not in src.lower():
                        if src.startswith('//'):
                            src = 'https:' + src
                        _add('Default', urljoin(self.site, src))

        for cls in ['player-embed', 'video-content', 'megavid']:
            cont = soup.find(class_=cls)
            if cont:
                for ifr in cont.find_all('iframe'):
                    src = (ifr.get('src') or '').strip()
                    if src and 'about:blank' not in src.lower():
                        if src.startswith('//'):
                            src = 'https:' + src
                        _add('Server', urljoin(self.site, src))
        return mirrors

    # ============================================================
    # PARSING HELPERS
    # ============================================================
    def _parse_article_fast(self, article):
        try:
            link = article.find('a', href=True)
            if not link:
                return None
            href = link.get('href', '').strip()
            if not href or self._is_bad_link(href):
                return None

            title = ''
            title_elem = article.find(['h2', 'h3', 'h4'])
            if title_elem:
                title = title_elem.get_text(strip=True)
            if not title:
                img = article.find('img')
                if img and img.get('alt'):
                    title = img.get('alt', '').strip()
            if not title or self._is_notification_title(title):
                return None

            img_src = ''
            img = article.find('img')
            if img:
                for attr in ['src', 'data-src', 'data-lazy-src']:
                    if img.get(attr):
                        img_src = img.get(attr)
                        break

            year = ''
            for pattern in self.year_patterns_compiled:
                m = pattern.search(article.get_text())
                if m:
                    year = m.group(1)
                    break

            remarks = ''
            status_elem = article.find(class_=['epx', 'bt', 'typez', 'quality', 'status'])
            if status_elem:
                remarks = status_elem.get_text(strip=True)

            return {
                'vod_id': self._make_relative_path(href),
                'vod_name': self._clean_html_text(title[:200]),
                'vod_pic': self._abs_url_oppa(img_src),
                'vod_year': year,
                'vod_remarks': remarks[:100] if remarks else '',
            }
        except Exception:
            return None

    def _parse_detail_fast(self, detail_soup, meta_soup):
        result = {'title': '', 'pic': '', 'year': '', 'area': '', 'remarks': '', 'content': ''}
        try:
            title_elem = detail_soup.find(['h1', 'h2'])
            if title_elem:
                result['title'] = title_elem.get_text(strip=True)
            if not result['title']:
                og_title = meta_soup.find('meta', property='og:title')
                if og_title:
                    result['title'] = og_title.get('content', '').split('|')[0].split('«')[0].strip()
            og_image = meta_soup.find('meta', property='og:image')
            if og_image:
                result['pic'] = og_image.get('content', '')
            if not result['pic']:
                img_elem = detail_soup.find('img')
                if img_elem:
                    for attr in ['src', 'data-src', 'data-lazy-src']:
                        if img_elem.get(attr):
                            result['pic'] = img_elem.get(attr)
                            break
            text_content = detail_soup.get_text()
            for pattern in self.year_patterns_compiled:
                m = pattern.search(text_content)
                if m:
                    result['year'] = m.group(1)
                    break
            area_map = {'korea': 'KR', 'china': 'CN', 'thailand': 'TH', 'japan': 'JP',
                        'indonesia': 'ID', 'taiwan': 'TW', 'philippines': 'PH',
                        'usa': 'US', 'india': 'IN', 'hong kong': 'HK'}
            lower_text = text_content.lower()
            for key, code in area_map.items():
                if key in lower_text:
                    result['area'] = code
                    break
            status_elem = detail_soup.find(class_=['status', 'completed', 'ongoing'])
            if status_elem:
                result['remarks'] = status_elem.get_text(strip=True)
            content_elem = detail_soup.find(class_=['entry-content', 'description', 'sinopsis'])
            if content_elem:
                result['content'] = content_elem.get_text(strip=True)[:800]
            result['title'] = self._clean_html_text(result['title'])
            result['content'] = self._clean_html_text(result['content'])
            result['remarks'] = self._clean_html_text(result['remarks'])
        except Exception as e:
            self.log(f'_parse_detail_fast error: {e}')
        return result

    def _parse_episodes_fast(self, episode_soup):
        episodes = []
        try:
            links = episode_soup.find_all('a', href=True)
            for link in links[:200]:
                try:
                    href = link.get('href', '').strip()
                    if not href or self._is_bad_link(href):
                        continue
                    text = link.get_text(strip=True)
                    if not text:
                        continue
                    if not re.search(r'episode|eps|ep[\s\-]*\d+', href, re.I) \
                            and not re.search(r'episode|eps|ep[\s\-]*\d+', text, re.I):
                        continue
                    ep_name = '1'
                    for pattern in self.episode_patterns_compiled:
                        m = pattern.search(text.lower())
                        if m:
                            ep_name = m.group(1)
                            break
                    if ep_name == '1':
                        m = re.search(r'episode[- ]?(\d+)', href, re.I)
                        if m:
                            ep_name = m.group(1)
                    episodes.append({
                        'name': ep_name,
                        'url': self._make_relative_path(href),
                    })
                except Exception:
                    continue
        except Exception as e:
            self.log(f'_parse_episodes_fast error: {e}')
        return episodes

    def _sort_episodes_fast(self, episodes):
        if not episodes:
            return []

        def sort_key(x):
            name = x.get('name', '')
            m = re.search(r'\d+', name)
            if m:
                return (0, int(m.group()))
            return (1, 999999)

        try:
            return sorted(episodes, key=sort_key)
        except Exception:
            return episodes

    def _find_video_fast(self, html):
        if not html:
            return None
        for pattern in self.video_patterns_compiled:
            for m in pattern.finditer(html):
                url = m.group(1)
                if not url or not url.startswith('http'):
                    continue
                low = url.lower()
                if any(x in low for x in ['google', 'youtube', 'schema.org',
                                           'facebook.com', 'twitter.com',
                                           'w3.org', 'googletagmanager',
                                           'google-analytics', 'blogger.com',
                                           'gravatar.com', 'jquery', 'bootstrap',
                                           '/thumbnail/', '.jpg', '.jpeg', '.png',
                                           '.gif', '.webp', '.css']):
                    continue
                return url
        return None

    def _fetch_tmdb_data(self, title, year, detail_dict):
        try:
            if not self.tmdb_key:
                return
            params = {'query': title, 'api_key': self.tmdb_key,
                      'language': 'id-ID', 'page': 1, 'include_adult': 'false'}
            resp = self.fetch(f'{self.tmdb_host}/search/tv', params=params,
                              headers=self.tmdb_headers, timeout=6)
            data = resp.json()
            if data.get('results'):
                r = data['results'][0]
                if r.get('name'): detail_dict['title'] = r['name']
                if r.get('poster_path'): detail_dict['pic'] = f"{self.phost}{r['poster_path']}"
                if r.get('overview'): detail_dict['content'] = r['overview']
                if r.get('first_air_date'):
                    detail_dict['year'] = self._validate_year(r['first_air_date'].split('-')[0])
        except Exception as e:
            self.log(f'TMDB error: {e}')

    def _is_bad_link(self, href):
        if not href:
            return True
        low = href.lower()
        bad_keywords = [
            'javascript:', '#', '?s=', '/wp-content/', 'disclaimer',
            '/tag/', '/category/', '/author/', '/page/', '/feed/',
            'notification', 'pemberitahuan', 'announcement',
            'pengumuman', 'telegram', 't.me', 'whatsapp',
            'facebook.com', 'twitter.com', 'instagram.com',
            '/search/', 'wp-login.php', '/comments/',
            '/privacy-policy', '/terms-of-service',
            '/contact', '/about', '/donate', '#respond',
            '#comments', 'mailto:', 'tel:',
        ]
        return any(b in low for b in bad_keywords)

    def _is_notification_link(self, href):
        if not href:
            return False
        low = href.lower()
        keywords = ['/notification', '/pemberitahuan', '/announcement',
                    '/pengumuman', '/disclaimer', '/telegram',
                    '/channel', '/broadcast', '#announce']
        return any(k in low for k in keywords)

    def _is_notification_title(self, title):
        if not title:
            return False
        low = title.lower()
        keywords = ['notification', 'pemberitahuan', 'announcement',
                    'pengumuman', '📢', '🔔', '⚡', '🚨',
                    'info:', 'update:', 'important:', 'penting:']
        return any(k in low for k in keywords)

    def _abs_url_oppa(self, src):
        if not src or src.strip() == '':
            return ''
        src = src.strip()
        if src.startswith('http'): return src
        if src.startswith('//'): return 'https:' + src
        if src.startswith('/'): return self.site + src
        return self.site + '/' + src

    def _make_relative_path(self, href):
        try:
            parsed = urlparse(href)
            if parsed.netloc and re.match(r'^\d+\.\d+\.\d+\.\d+', parsed.netloc):
                path = parsed.path
                if parsed.query:
                    path += '?' + parsed.query
                return path
            site_domains = ['oppa.biz', 'www.oppa.biz', 'oppadrama.biz',
                            '45.11.57.125', '212.86.121.175', '45.11.57.192']
            if parsed.netloc and any(d in parsed.netloc for d in site_domains):
                path = parsed.path
                if parsed.query:
                    path += '?' + parsed.query
                return path
            if not parsed.netloc:
                return href if href.startswith('/') else '/' + href
            return href
        except Exception:
            return href if href.startswith('/') else '/' + href

    def _clean_html_text(self, text):
        if not text:
            return ''
        try:
            text = htmlmod.unescape(text)
            text = re.sub(r'<[^>]+>', ' ', text)
            text = re.sub(r'\s+', ' ', text)
            return text.strip()
        except Exception:
            return text or ''

    def _validate_year(self, year_str):
        try:
            y = int(year_str)
            if 1900 <= y <= self.current_year + 2:
                return str(y)
        except Exception:
            pass
        return ''

    def log(self, message, level="INFO"):
        try:
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            line = f"[{ts}] [{level}] {message}"

            print(f"[OPPADRAMA] {line}")

            if ENABLE_LOG_FILE:
                try:
                    with open(self.LOG_FILE, 'a', encoding='utf-8') as f:
                        f.write(line + '\n')
                except Exception:
                    pass
        except Exception:
            pass