
// 从fongmi/ok壳子内置目录加载cheerio 或者本地自备
import cheerio from 'assets://js/lib/cheerio.min.js';
// import cheerio from '../lib/cheerio.min.js';

// 备用网址列表
const sites = [
    'https://xingba111.com',
    'https://api.xgbbk8.com',
    'https://sex8zy1.com',
    'https://sex8zy2.com',
    'https://sex8zy3.com',
    'https://sex8zy4.com',
    'https://sex8zy5.com',
    'https://sex8zy6.com',
    'https://sex8zy7.com',
    'https://sex8zy8.com',
    'https://sex8zy9.com',
]
const UA = `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36`
function safeJsonParse(json) {
    try {
        return typeof json === "string" ? JSON.parse(json) : json;
    } catch (e) {
        mylog('safeJsonParse err', e)
        return json;
    }
}

async function myFetch(url, options = {}) {
    let res = null;
    try {
        res = await req(url, {
            method: options?.method || "get",
            headers: { "user-agent": UA },
            timeout: 10000,
            ...options
        })
        return safeJsonParse(res?.content)
    } catch (err) {
        mylog("myfetch err ", err)
        return res?.content
    }
}

function backErr(err) {

    mylog(err)
    return JSON.stringify({ msg: err.message || String(err) })
}

function mylog() {
    const TAG = "杏吧资源🌐";
    console.log(TAG, ...arguments)
}

const baseUrl = sites[1];

async function init(ext) { }

async function homeVod() {
    return JSON.stringify({ list: [] });
}

async function home(filter) {
    try {
        // 请求 API 列表接口获取基础数据
        const apiUrl = `${baseUrl}/api.php/provide/vod/?ac=list`;
        mylog('apiUrl', apiUrl)
        const res = await myFetch(apiUrl);

        let classes = res.class || []
        classes = classes.filter(item => item.type_pid !== 0 && item.type_pid !== 98)
        mylog('classes', classes)
        if (!classes) {
            throw new Error('分类获取失败')
        }



        return JSON.stringify({
            class: classes,
            filters: {} // 如果需要分类筛选配置可以在这里写
        });
    } catch (err) {
        return backErr(err)
    }
}

function formatCodeAndNamefromName(vod_nameText) {
    let rawText = (vod_nameText || '').trim();
    let vod_remarks = '';
    let vod_name = rawText;


    const regex = /^([A-Z0-9]+(?:[-–—\s]+[A-Z0-9]+)*)(?:[-–—\s]+)(.*)$/i;
    const match = rawText.match(regex);

    mylog("match result:", match);

    if (match) {
        const code = match[1]; // 提取到的番号
        const rest = match[2]; // 剥离番号后的纯名称

        if (code) {
            vod_remarks = code.trim();
        }
        if (rest && rest.trim()) {
            vod_name = rest.trim();
        }
    }

    return { vod_remarks, vod_name };
}

async function detail(id) {
    try {
        let params = [
            'ac=detail',
            `ids= ${id}`
        ]
        let url = `${baseUrl}/api.php/provide/vod/?${params.join('&')}`
        mylog('detailurl', url)
        let data = await myFetch(url)
        let list = []
        if (Array.isArray(data?.list)) {
            list = data.list.map(it => {
                const { vod_name, vod_remarks } = formatCodeAndNamefromName(it.vod_name)

                return {
                    vod_id: it.vod_name,
                    vod_name: vod_name,
                    vod_pic: it.vod_pic,
                    vod_remarks: vod_remarks,
                    vod_year: it.vod_pubdate || it.vod_year,
                    type_name: it.type_name,
                    vod_area: it.vod_area,
                    vod_lang: it.vod_lang,
                    vod_content: it.vod_content,
                    vod_play_from: it.vod_play_from,
                    vod_play_url: it.vod_play_url
                };
            }).filter(it => it.vod_id);
        }

        return JSON.stringify({ list })

    } catch (err) {
        return backErr(err)
    }
}

async function category(tid, pg = 1, filter, extend = {}) {
    try {
        let page = parseInt(pg) || 1;
        let params = [
            `mid=1`,
            `tid=${tid}`,
            `page=${page}`,
            `limit=30`
        ];
        const apiUrl = `${baseUrl}/index.php/ajax/data?${params.join('&')}`;
        mylog("ajax category url ->", apiUrl);

        const data = await myFetch(apiUrl);
        if (!data) throw new Error("API 请求无响应");
        let list = [];
        if (Array.isArray(data?.list)) {
            list = data.list.map(it => {

                const { vod_name, vod_remarks } = formatCodeAndNamefromName(it.vod_name)

                mylog({ vod_name, vod_remarks })
                return {
                    vod_id: it.vod_id,
                    vod_name: vod_name,
                    vod_pic: it.vod_pic,
                    vod_remarks: vod_remarks,
                    vod_year: it.vod_pubdate || it.vod_year,
                    land: 1,
                    ratio: 4 / 3

                };
            }).filter(it => it.vod_id);
        }
        const pagecount = parseInt(data?.pagecount) || 1;
        const total = parseInt(data?.total) || list.length;
        return JSON.stringify({
            list,
            pagecount: pagecount,
        });
    } catch (err) {
        return backErr(err, 'category');
    }
}
async function search(keyword, quick, pg) {
    let page = pg ? parseInt(pg) : 1;
    try {
        const searchUrl = `${baseUrl}/index.php/ajax/suggest?mid=1&wd=${encodeURIComponent(keyword)}&limit=30`;
        mylog("ajax searchUrl:", searchUrl);
        const data = await myFetch(searchUrl)
        if (!data) throw new Error("搜索请求未返回数据");

        let list = [];
        if (Array.isArray(data?.list)) {
            list = data.list.map(it => ({
                vod_id: it.id,
                vod_name: it.name,
                vod_pic: it.pic,
                vod_remarks: ''
            })).filter(it => it.vod_id);
        }

        return JSON.stringify({
            list,
            pagecount: data.pagecount
        });
    } catch (err) {
        return backErr(err);
    }

}

async function play(flag, id, vipFlags) {
    mylog('play id:', id);
    let playUrl = id;
    return JSON.stringify({
        parse: 0,
        url: playUrl,
        artwork: '',
        header: {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
    });
}

export default { init, home, homeVod, category, detail, play, search }