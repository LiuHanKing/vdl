"""前端页面（单文件内嵌，由 server.py 返回给浏览器）。

页面里的应用名和版本号用占位符，渲染时从 version.py 填入，
保证界面显示与 APK 版本永远一致。
"""
from version import APP_NAME, VERSION

_PAGE = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__APP_NAME__</title>
<style>
:root{--bg:#0f1115;--panel:#171a21;--line:#262b36;--fg:#e6e9ef;--muted:#8b93a7;--acc:#4f8cff;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.6 -apple-system,"PingFang SC","Helvetica Neue",Arial,sans-serif;padding:24px}
.wrap{max-width:1040px;margin:0 auto}
h1{font-size:20px;margin:0 0 4px}
.ver{font-size:12px;font-weight:400;color:var(--muted);margin-left:6px;letter-spacing:.5px}
.sub{color:var(--muted);font-size:12px;margin-bottom:18px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px;margin-bottom:16px}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
input[type=text],select{background:#0d1017;border:1px solid var(--line);color:var(--fg);border-radius:8px;padding:9px 11px;font-size:13px;outline:none}
input[type=text]:focus,select:focus{border-color:var(--acc)}
#url{flex:1;min-width:320px}
button{background:var(--acc);color:#fff;border:0;border-radius:8px;padding:9px 16px;font-size:13px;cursor:pointer;font-weight:600}
button:hover{filter:brightness(1.1)}
button:disabled{opacity:.45;cursor:not-allowed}
button.ghost{background:#232a37;color:var(--fg);font-weight:500}
button.sm{padding:5px 10px;font-size:12px;font-weight:500}
.meta{display:flex;gap:14px;align-items:flex-start;margin-top:14px}
.thumb{width:180px;height:112px;object-fit:cover;border-radius:8px;background:#000;flex:none}
.tinfo{flex:1;min-width:0}
.title{font-weight:600;font-size:15px;margin-bottom:6px;word-break:break-all}
.kv{color:var(--muted);font-size:12px}
table{width:100%;border-collapse:collapse;margin-top:10px;font-size:13px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line)}
th{color:var(--muted);font-weight:500;font-size:12px}
tr:hover td{background:#1d222c}
.tag{display:inline-block;padding:1px 7px;border-radius:5px;font-size:11px;background:#22293a;color:#a9b4cc}
.tag.audio{background:#2a2a1d;color:#d8c48a}
.tag.both{background:#1d2a24;color:#8fd0a9}
.task{background:#12161d;border:1px solid var(--line);border-radius:10px;padding:12px;margin-top:10px}
.task .head{display:flex;justify-content:space-between;gap:10px;font-size:13px}
.task .name{font-weight:600;word-break:break-all}
.bar{height:8px;background:#0b0e14;border-radius:99px;overflow:hidden;margin:9px 0}
.bar>i{display:block;height:100%;width:0;background:linear-gradient(90deg,#4f8cff,#7ad0ff);transition:width .3s}
.task .foot{color:var(--muted);font-size:12px;display:flex;justify-content:space-between;gap:10px}
.err{color:#ff9a9a;white-space:pre-wrap;font-size:12px;margin-top:8px}
.ehint{color:#e6c07b;font-size:12px;margin-top:8px;line-height:1.6}
.warn{color:#e6c07b;font-size:12px;margin-top:10px}
.hint{color:var(--muted);font-size:12px}
.dirlabel{color:#1a7f37;font-weight:500;word-break:break-all}
.qsize{color:#1a7f37;font-size:12px;font-weight:500}
.plbox{border-top:1px solid var(--line);margin-top:14px;padding-top:14px}
.plhead{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
.eps{display:grid;grid-template-columns:repeat(auto-fill,minmax(58px,1fr));gap:6px;margin-top:10px;max-height:320px;overflow:auto;padding-right:4px}
.ep{border:1px solid var(--line);background:#0d1017;border-radius:7px;padding:6px 4px;text-align:center;font-size:12px;cursor:pointer;color:var(--muted);user-select:none}
.ep:hover{border-color:var(--acc)}
.ep.on{background:#1e3a66;border-color:var(--acc);color:#dce9ff;font-weight:600}
.sline{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
.sites{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:8px;margin-top:10px}
.ghint{font-size:12px;color:#7ad0ff;font-weight:600;margin-top:14px}
.site{border:1px solid var(--line);background:#12161d;border-radius:9px;padding:9px 10px}
.site .n{display:flex;align-items:center;gap:7px;font-size:13px;font-weight:600}
.site .d{color:var(--muted);font-size:11px;margin-top:4px;line-height:1.5}
.dot{width:7px;height:7px;border-radius:99px;flex:0 0 auto}
.dot.full{background:#3ddc84}.dot.part{background:#e6c07b}.dot.none{background:#6b7280}
.tag{font-size:11px;color:var(--muted);border:1px solid var(--line);border-radius:99px;padding:2px 9px}
.tag b{color:#7ad0ff;font-weight:600}
.ehead{display:flex;justify-content:space-between;align-items:center;font-size:13px;color:var(--muted)}
.etitle{font-size:15px;font-weight:600;color:#ff9a9a;margin-top:10px}
.edetail{color:var(--fg);font-size:13px;margin-top:8px;line-height:1.6}
.eaction{color:#e6c07b;font-size:13px;margin-top:8px;line-height:1.6}
.eraw{margin-top:10px;font-size:12px;color:var(--muted)}
.eraw summary{cursor:pointer;color:var(--muted)}
.eraw pre{white-space:pre-wrap;word-break:break-all;background:#0b0e14;border:1px solid var(--line);border-radius:7px;padding:8px;margin-top:6px;color:#9aa3b5;max-height:180px;overflow:auto}
.task .acts{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.task .acts a{text-decoration:none}
</style>
</head>
<body>
<div class="wrap">
  <h1>__APP_NAME__ <span class="ver">v__VERSION__</span></h1>
  <div class="sub">本地运行 · 内核 yt-dlp · 国内外主流平台自动识别，自动选对应解析方式 <span id="env"></span></div>

  <div class="card">
    <div class="sline">
      <span class="hint" id="snames">支持的网站加载中…</span>
      <button class="ghost sm" id="sbtn" onclick="toggleSites()">支持平台详情</button>
    </div>
    <div id="sdetail" style="display:none">
      <div class="ghint">国内平台</div>
      <div class="sites" id="sites_cn"></div>
      <div class="ghint">全球平台</div>
      <div class="sites" id="sites_global"></div>
      <div class="hint" style="margin-top:10px">绿点＝完整支持（含合集）　黄点＝部分支持（多为会员/登录限制）</div>
    </div>
  </div>

  <div class="card">
    <div class="row">
      <input id="url" type="text" placeholder="直接粘贴整段分享文案也行，会自动提取链接">
      <button id="btnInfo" onclick="analyze()">解析</button>
    </div>
    <div class="row" style="margin-top:10px">
      <span id="siteTag" class="tag" style="display:none"></span>
    </div>
    <div class="row" style="margin-top:10px">
      <select id="cookies">
        <option value="">Cookie：不使用</option>
        <option value="chrome">从 Chrome 读取</option>
        <option value="safari">从 Safari 读取</option>
        <option value="edge">从 Edge 读取</option>
        <option value="firefox">从 Firefox 读取</option>
      </select>
      <select id="stealth">
        <option value="1">反爬增强：开（推荐）</option>
        <option value="0">反爬增强：关</option>
      </select>
      <input id="proxy" type="text" placeholder="代理（可选）如 http://127.0.0.1:7890" style="flex:1;min-width:200px">
    </div>
    <div id="warn"></div>
  </div>

  <div class="card" id="errbox" style="display:none">
    <div class="ehead">
      <span>解析结果</span>
      <button class="ghost sm" onclick="closeErr()">关闭</button>
    </div>
    <div id="errbody"></div>
  </div>

  <div class="card" id="result" style="display:none">
    <div class="meta">
      <img id="thumb" class="thumb" alt="">
      <div class="tinfo">
        <div class="title" id="vtitle"></div>
        <div class="kv" id="vmeta"></div>
        <div class="row" style="margin-top:12px">
          <span class="kv" id="qwrap">画质：</span>
          <select id="quality"></select>
          <span class="qsize" id="qsize"></span>
          <button onclick="downloadSingle()">下载此视频</button>
        </div>
        <div class="kv" id="sniffnote" style="display:none;margin-top:8px;color:#1a7f37">
          这个站点 yt-dlp 认不出，已用嗅探拿到真实播放地址，可直接下载。
        </div>
      </div>
    </div>

    <div class="plbox" id="plbox" style="display:none">
      <div class="plhead">
        <b id="pltitle"></b>
        <div class="row">
          <button id="btnAll" onclick="downloadAll()">下载全部</button>
          <button class="ghost sm" onclick="selectAll()">全选</button>
          <button class="ghost sm" onclick="selectNone()">全不选</button>
          <input id="rangeInput" type="text" placeholder="如 1-10,15,20-30" style="width:190px">
          <button class="ghost sm" onclick="applyRange()">按范围选</button>
          <button class="ghost" onclick="downloadPlaylist()">下载选中集</button>
        </div>
      </div>
      <div class="kv" id="plinfo" style="margin-top:8px"></div>
      <div class="eps" id="eps"></div>
    </div>

    <table>
      <thead><tr><th>类型</th><th>清晰度</th><th>编码</th><th>大小</th><th></th></tr></thead>
      <tbody id="rows"></tbody>
    </table>
  </div>

  <div class="card">
    <div class="row" style="justify-content:space-between;align-items:center">
      <b>下载任务</b>
      <div class="row" style="gap:8px;align-items:center">
        <span class="hint">保存到：<span id="dir" class="dirlabel"></span></span>
        <button class="ghost sm" onclick="pickDir()">更改目录</button>
        <button class="ghost sm" onclick="openDir()">打开目录</button>
      </div>
    </div>
    <div id="tasks"><div class="hint" style="margin-top:8px">暂无任务</div></div>
  </div>
</div>

<script>
let CURRENT = null;
let FFMPEG = true;
let PRESETS = [];
let SELECTED = new Set();
const IS_ANDROID = /Android/i.test(navigator.userAgent);

function api(path, body){
  const t = new URLSearchParams(location.search).get("t");
  if (t) path += (path.includes("?") ? "&" : "?") + "t=" + encodeURIComponent(t);
  return fetch(path, {
    method: body ? "POST" : "GET",
    headers: {"Content-Type":"application/json"},
    body: body ? JSON.stringify(body) : undefined
  }).then(r => r.json());
}

function payload(){
  return {
    url: document.getElementById("url").value.trim(),
    cookies: document.getElementById("cookies").value,
    stealth: document.getElementById("stealth").value === "1",
    proxy: document.getElementById("proxy").value.trim()
  };
}

function esc(s){ return (s||"").replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }

function showErr(r){
  const box = document.getElementById("errbox");
  const body = document.getElementById("errbody");
  const title = r.title || "解析失败";
  const detail = r.detail || r.error || "";
  const action = r.action || "";
  const raw = r.raw || "";
  let h = '<div class="etitle">' + esc(title) + '</div>';
  if(detail) h += '<div class="edetail">' + esc(detail) + '</div>';
  if(action) h += '<div class="eaction"><b>怎么办：</b>' + esc(action) + '</div>';
  if(raw) h += '<details class="eraw"><summary>查看原始信息</summary><pre>' + esc(raw) + '</pre></details>';
  body.innerHTML = h;
  box.style.display = "";
}

function closeErr(){ document.getElementById("errbox").style.display = "none"; }

let SITES = [];
const LEVEL_TXT = {full:"完整支持", part:"部分支持", none:"暂不支持"};

function renderSites(cn, global){
  SITES = (cn || []).concat(global || []);
  const okCn = (cn || []).filter(s => s.level !== "none");
  const okGl = (global || []).filter(s => s.level !== "none");
  document.getElementById("snames").textContent =
    "支持 " + (okCn.length + okGl.length) + " 个平台（国内 " + okCn.length +
    " · 全球 " + okGl.length + "）：" + okCn.map(s => s.name).concat(okGl.map(s => s.name)).join(" · ");
  const tpl = s =>
    '<div class="site"><div class="n"><span class="dot ' + s.level + '"></span>' + esc(s.name) + '</div>' +
    '<div class="d">' + LEVEL_TXT[s.level] + (s.collect ? ' · ' + esc(s.collect) : '') +
    (s.note ? '<br>' + esc(s.note) : '') + '</div></div>';
  document.getElementById("sites_cn").innerHTML = (cn || []).map(tpl).join("");
  document.getElementById("sites_global").innerHTML = (global || []).map(tpl).join("");
}

function toggleSites(){
  const d = document.getElementById("sdetail"), b = document.getElementById("sbtn");
  const open = d.style.display === "none";
  d.style.display = open ? "" : "none";
  b.textContent = open ? "收起详情" : "支持平台详情";
}

function detectSite(text){
  const tag = document.getElementById("siteTag");
  const m = (text || "").match(/https?:\/\/([^\s\/?#]+)/i);
  if(!m){ tag.style.display = "none"; return; }
  const host = m[1].toLowerCase();
  const hit = SITES.find(s => s.hosts.some(h => host === h || host.endsWith("." + h)));
  if(!hit){ tag.style.display = "none"; return; }
  tag.style.display = "";
  tag.innerHTML = "识别到平台：<b>" + esc(hit.name) + "</b> · " + LEVEL_TXT[hit.level];
}

function fmtDur(s){
  s = Math.round(s || 0);
  const h = Math.floor(s/3600), m = Math.floor((s%3600)/60), sec = s%60;
  if(h) return h + ":" + String(m).padStart(2,"0") + ":" + String(sec).padStart(2,"0");
  return m + ":" + String(sec).padStart(2,"0");
}

async function loadStatus(){
  const s = await api("/api/status");
  FFMPEG = s.ffmpeg;
  PRESETS = s.presets || [];
  renderSites(s.sites_cn || [], s.sites_global || []);
  document.getElementById("env").textContent = "· yt-dlp " + (s.ytdlp || "未检测到") + " · ffmpeg " + (s.ffmpeg ? "已就绪" : "未安装");
  document.getElementById("dir").textContent = s.dir;
  const st = document.getElementById("stealth");
  if(st && !s.stealth){
    st.value = "0";
    st.disabled = true;
    st.title = "当前内核不支持指纹伪装，请使用内置独立内核";
  }
  document.getElementById("warn").innerHTML = s.ffmpeg ? "" :
    '<div class="warn">⚠ 未检测到 ffmpeg：B站高清视频的画面与声音是分开的，需要 ffmpeg 合并。' +
    '<button class="ghost sm" style="margin-left:8px" onclick="installFFmpeg()">安装 ffmpeg</button></div>';
  const sel = document.getElementById("quality");
  sel.innerHTML = "";
  PRESETS.forEach(p => {
    const o = document.createElement("option");
    o.value = p.key; o.textContent = p.label;
    sel.appendChild(o);
  });
  const saved = localStorage.getItem("vdl_quality");
  sel.value = PRESETS.some(p => p.key === saved) ? saved : "best";
  sel.onchange = () => localStorage.setItem("vdl_quality", sel.value);
  fillQualityLabels({});
}

function fillQualityLabels(est){
  const sel = document.getElementById("quality");
  const keep = sel.value;
  sel.innerHTML = "";
  PRESETS.forEach(p => {
    const o = document.createElement("option");
    o.value = p.key;
    const size = est && est[p.key];
    o.textContent = p.label + (size ? " · 约 " + size : "");
    sel.appendChild(o);
  });
  if(PRESETS.some(p => p.key === keep)) sel.value = keep;
  const cur = sel.selectedOptions[0];
  const badge = document.getElementById("qsize");
  if(badge){
    const size = est && est[sel.value];
    badge.textContent = size ? "预计大小 " + size : "";
  }
  sel.onchange = () => {
    localStorage.setItem("vdl_quality", sel.value);
    const size = est && est[sel.value];
    if(badge) badge.textContent = size ? "预计大小 " + size : "";
  };
}

async function analyze(){
  const p = payload();
  if(!p.url){ alert("请先粘贴链接"); return; }
  const btn = document.getElementById("btnInfo");
  btn.disabled = true; btn.textContent = "解析中…";
  try{
    const r = await api("/api/info", p);
    if(!r || r.title === undefined || r.detail){ showErr(r || {}); return; }
    if(r.url) document.getElementById("url").value = r.url;
    CURRENT = r;
    document.getElementById("result").style.display = "";
    document.getElementById("vtitle").textContent = r.title || "(无标题)";
    const parts = [];
    if(r.uploader) parts.push(r.uploader);
    if(r.duration) parts.push("时长 " + fmtDur(r.duration));
    if(r.extractor) parts.push(r.extractor);
    document.getElementById("vmeta").textContent = parts.join(" · ");
    const t = document.getElementById("thumb");
    if(r.thumbnail){
      t.src = "/api/thumb?u=" + encodeURIComponent(r.thumbnail);
      t.style.display="";
      t.onerror = () => { t.style.display="none"; };
    } else { t.style.display="none"; }
    renderRows(r.formats, r.ffmpeg);
    fillQualityLabels(r.est_text || {});
    renderPlaylist(r.playlist);
    const qwrap = document.getElementById("qwrap");
    if(qwrap) qwrap.style.display = r.sniff ? "none" : "";
    const note = document.getElementById("sniffnote");
    if(note) note.style.display = r.sniff ? "" : "none";
  }catch(e){
    alert("请求出错：" + e);
  }finally{
    btn.disabled = false; btn.textContent = "解析";
  }
}

function renderPlaylist(pl){
  const box = document.getElementById("plbox");
  const eps = document.getElementById("eps");
  eps.innerHTML = ""; SELECTED = new Set();
  if(!pl || !pl.entries || pl.entries.length <= 1){
    box.style.display = "none";
    return;
  }
  box.style.display = "";
  const sniffed = !!(CURRENT && CURRENT.sniff);
  document.getElementById("pltitle").textContent =
    (sniffed ? "剧集 · 共 " : "合集 · 共 ") + pl.entries.length + " 集";
  const total = pl.entries.reduce((a,e) => a + (e.duration||0), 0);
  document.getElementById("plinfo").textContent = total
    ? "总时长约 " + fmtDur(total)
    : "嗅探到直链，可勾选后下载";
  pl.entries.forEach(e => {
    const d = document.createElement("div");
    d.className = "ep";
    d.dataset.index = e.index;
    d.textContent = e.index;
    d.title = e.title + (e.duration ? "（" + fmtDur(e.duration) + "）" : "");
    d.onclick = () => toggleEp(e.index);
    eps.appendChild(d);
  });
  selectAll();
}

function toggleEp(i){
  if(SELECTED.has(i)) SELECTED.delete(i); else SELECTED.add(i);
  syncEps();
}

function syncEps(){
  document.querySelectorAll(".ep").forEach(d => {
    d.classList.toggle("on", SELECTED.has(Number(d.dataset.index)));
  });
  const n = SELECTED.size;
  const info = document.getElementById("plinfo");
  const total = CURRENT && CURRENT.playlist ? CURRENT.playlist.entries.reduce((a,e)=>a+(e.duration||0),0) : 0;
  info.textContent = total
    ? "已选 " + n + " 集 · 总时长约 " + fmtDur(total)
    : "已选 " + n + " 集";
}

function selectAll(){
  if(!CURRENT || !CURRENT.playlist) return;
  CURRENT.playlist.entries.forEach(e => SELECTED.add(e.index));
  syncEps();
}

function selectNone(){
  SELECTED.clear(); syncEps();
}

function parseRange(str){
  const out = [];
  str.split(",").forEach(seg => {
    seg = seg.trim();
    if(!seg) return;
    const m = seg.match(/^(\d+)\s*-\s*(\d+)$/);
    if(m){
      let a = Number(m[1]), b = Number(m[2]);
      if(a > b){ const t = a; a = b; b = t; }
      for(let i = a; i <= b; i++) out.push(i);
    }else if(/^\d+$/.test(seg)){
      out.push(Number(seg));
    }
  });
  return out;
}

function applyRange(){
  if(!CURRENT || !CURRENT.playlist){ return; }
  const valid = new Set(CURRENT.playlist.entries.map(e => e.index));
  const list = parseRange(document.getElementById("rangeInput").value);
  if(!list.length){ alert("范围格式不对，示例：1-10,15,20-30"); return; }
  SELECTED = new Set(list.filter(i => valid.has(i)));
  syncEps();
}

function renderRows(rows, ffmpeg){
  const tb = document.getElementById("rows");
  tb.innerHTML = "";
  if(!rows.length){
    tb.innerHTML = '<tr><td colspan="5" class="hint">没有可用格式</td></tr>';
    return;
  }
  rows.forEach(f => {
    const tr = document.createElement("tr");
    const needMerge = f.kind === "video" && !ffmpeg;
    const cls = f.kind === "audio" ? "audio" : (f.kind === "both" ? "both" : "");
    const kindText = f.kind === "audio" ? "音频" : (f.kind === "both" ? "音视频" : "视频");
    tr.innerHTML =
      '<td><span class="tag ' + cls + '">' + kindText + '</span></td>' +
      '<td>' + esc(f.label) + '</td>' +
      '<td class="kv">' + esc([f.vcodec, f.acodec].filter(Boolean).join(" / ")) + '</td>' +
      '<td class="kv">' + esc(f.size) + '</td>' +
      '<td style="text-align:right"><button class="ghost sm" ' + (needMerge ? 'disabled title="需要 ffmpeg 才能合并"' : '') +
      ' onclick="downloadFormat(\'' + f.id + '\')">下载</button></td>';
    tb.appendChild(tr);
  });
}

function presetFmt(){
  const key = document.getElementById("quality").value;
  const p = PRESETS.find(x => x.key === key);
  return p ? p.fmt : "bv*+ba/b";
}

async function downloadSingle(){
  const p = payload();
  if(!p.url){ alert("请先解析链接"); return; }
  if(CURRENT && CURRENT.sniff){
    const s = CURRENT.sniff;
    const r = await api("/api/download", Object.assign({}, p, {
      mode: "sniff",
      format: "bv*+ba/b",
      items: [1],
      origin: s.origin,
      vod_id: s.vod_id,
      episodes: s.episodes,
      title: (CURRENT.title || p.url) + " · 第 1 集"
    }));
    if(r.error) alert("下载失败：" + r.error);
    return;
  }
  const r = await api("/api/download", Object.assign({}, p, {
    mode: "single",
    format: presetFmt(),
    title: (CURRENT && CURRENT.title) || p.url
  }));
  if(r.error) alert("下载失败：" + r.error);
}

async function downloadFormat(fmtId){
  const p = payload();
  if(!p.url){ alert("请先解析链接"); return; }
  const r = await api("/api/download", Object.assign({}, p, {
    mode: "single",
    format: fmtId,
    title: ((CURRENT && CURRENT.title) || p.url) + " [" + fmtId + "]"
  }));
  if(r.error) alert("下载失败：" + r.error);
}

async function downloadPlaylist(){
  const p = payload();
  if(!p.url){ alert("请先解析链接"); return; }
  if(!SELECTED.size){ alert("请先选择要下载的集数"); return; }
  const items = Array.from(SELECTED).sort((a,b) => a-b);
  if(CURRENT && CURRENT.sniff){
    const s = CURRENT.sniff;
    const r = await api("/api/download", Object.assign({}, p, {
      mode: "sniff",
      format: "bv*+ba/b",
      items: items,
      origin: s.origin,
      vod_id: s.vod_id,
      episodes: s.episodes,
      title: (CURRENT.playlist_title || CURRENT.title || p.url) + " · 共 " + items.length + " 集"
    }));
    if(r.error) alert("下载失败：" + r.error);
    return;
  }
  const r = await api("/api/download", Object.assign({}, p, {
    mode: "playlist",
    format: presetFmt(),
    items: items,
    title: (CURRENT.playlist_title || CURRENT.title || p.url) + " · 共 " + items.length + " 集"
  }));
  if(r.error) alert("下载失败：" + r.error);
}

async function downloadAll(){
  const p = payload();
  if(!p.url){ alert("请先解析链接"); return; }
  if(!CURRENT || !CURRENT.playlist) return;
  const n = CURRENT.playlist.entries.length;
  const q = document.getElementById("quality").selectedOptions[0];
  if(!confirm("将下载整个合集共 " + n + " 集\n画质：" + (q ? q.textContent : "最高画质") + "\n\n继续？")) return;
  const btn = document.getElementById("btnAll");
  btn.disabled = true; btn.textContent = "已提交…";
  if(CURRENT.sniff){
    const s = CURRENT.sniff;
    const r = await api("/api/download", Object.assign({}, p, {
      mode: "sniff",
      format: "bv*+ba/b",
      items: [],
      origin: s.origin,
      vod_id: s.vod_id,
      episodes: s.episodes,
      title: (CURRENT.playlist_title || CURRENT.title || p.url) + " · 全 " + n + " 集"
    }));
    btn.disabled = false; btn.textContent = "下载整个合集";
    if(r.error) alert("下载失败：" + r.error);
    return;
  }
  const r = await api("/api/download", Object.assign({}, p, {
    mode: "playlist",
    format: presetFmt(),
    items: [],
    title: (CURRENT.playlist_title || CURRENT.title || p.url) + " · 全 " + n + " 集"
  }));
  btn.disabled = false; btn.textContent = "下载整个合集";
  if(r.error) alert("下载失败：" + r.error);
}

async function openDir(){
  try{
    const r = await api("/api/reveal", {});
    if(r && r.ok === false){
      alert("无法打开目录：" + (r.error || "系统没有可用的文件管理器"));
    }
  }catch(e){
    alert("无法打开目录：" + e);
  }
}

async function pickDir(){
  try{
    const r = await api("/api/pick-dir", {});
    if(r.error){ alert("无法更改目录：" + r.error); return; }
    if(r.dir) document.getElementById("dir").textContent = r.dir;
  }catch(e){
    alert("无法打开目录选择框：" + e);
  }
}

async function installFFmpeg(){
  const w = document.getElementById("warn");
  w.innerHTML = '<div class="warn">正在下载 ffmpeg，约 19MB，请稍候…</div>';
  try{
    const r = await api("/api/install-ffmpeg", {});
    if(r.ok){ await loadStatus(); }
    else { w.innerHTML = '<div class="warn">下载失败，请检查网络后重试。</div>'; }
  }catch(e){
    w.innerHTML = '<div class="warn">下载失败：' + esc(String(e)) + '</div>';
  }
}

async function poll(){
  try{
    const r = await api("/api/tasks");
    const box = document.getElementById("tasks");
    if(!r.tasks.length){ box.innerHTML = '<div class="hint" style="margin-top:8px">暂无任务</div>'; return; }
    box.innerHTML = "";
    r.tasks.forEach(t => {
      const d = document.createElement("div");
      d.className = "task";
      const statusText = {
        running:"下载中", done:"已完成", error:"失败", canceled:"已取消",
        pending:"准备中", interrupted:"已中断（可继续）", paused:"已暂停（可继续）"
      }[t.status] || t.status;
      let detail = "";
      let detailHtml = false;
      if(t.status === "running"){
        detail = (t.percent||0).toFixed(1) + "%";
        if(t.item_total) detail += " · 第 " + t.item_index + "/" + t.item_total + " 集";
        if(t.speed) detail += " · " + t.speed;
        if(t.eta && t.eta !== "Unknown") detail += " · 剩余 " + t.eta;
        if(t.stage) detail += " · " + t.stage;
      }else if(t.status === "paused"){
        detail = (t.percent||0).toFixed(1) + "%";
        if(t.item_total) detail += " · 第 " + t.item_index + "/" + t.item_total + " 集";
        detail += " · 已暂停，点「继续下载」接着下";
      }else{
        if(t.file){
          const name = t.file.split(/[\\/]/).pop() || t.file;
          detail = '<a href="#" onclick="playFile(\'' + t.id + '\');return false" style="color:#4f8cff">' + esc(name) + '</a>';
          detailHtml = true;
        }else{
          detail = (t.percent ? (t.percent||0).toFixed(1) + "% · " : "") + statusText;
        }
      }
      const acts = [];
      if(t.status === "running") acts.push('<a href="#" onclick="pause(\'' + t.id + '\');return false" style="color:#ffc857">暂停</a>');
      if(t.status === "running") acts.push('<a href="#" onclick="cancel(\'' + t.id + '\');return false" style="color:#ff9a9a">取消</a>');
      if(t.can_resume) acts.push('<a href="#" onclick="resume(\'' + t.id + '\');return false" style="color:#3ddc84">继续下载</a>');
      if(t.status === "done" && t.file) acts.push('<a href="#" onclick="playFile(\'' + t.id + '\');return false" style="color:#4f8cff">播放</a>');
      if(t.status === "done") acts.push('<a href="#" onclick="reveal(\'' + t.id + '\');return false" style="color:#4f8cff">' + (IS_ANDROID ? "在文件管理器中显示" : "在 Finder 显示") + '</a>');
      d.innerHTML =
        '<div class="head"><span class="name">' + esc(t.title) + '</span><span class="kv">' + statusText + '</span></div>' +
        '<div class="bar"><i style="width:' + Math.min(t.percent||0,100) + '%"></i></div>' +
        '<div class="foot"><span>' + (detailHtml ? detail : esc(detail)) + '</span><span class="acts">' + acts.join("") + '</span></div>' +
        (t.hint ? '<div class="ehint"><b>' + esc(t.hint.title) + '</b> ' + esc(t.hint.action) + '</div>' : '') +
        (t.error ? '<details class="eraw"><summary>查看原始信息</summary><pre>' + esc(t.error) + '</pre></details>' : '');
      box.appendChild(d);
    });
  }catch(e){}
}

async function cancel(id){ await api("/api/cancel", {id}); }
async function pause(id){
  const r = await api("/api/pause", {id});
  if(r.error) alert("无法暂停：" + r.error);
}
async function resume(id){
  const r = await api("/api/resume", {id});
  if(r.error) alert("无法继续：" + r.error);
}
async function reveal(id){ await api("/api/reveal", {id}); }
async function playFile(id){
  try{
    const r = await api("/api/open", {id});
    if(r && r.ok === false){
      alert("无法打开文件：" + (r.error || "没有可用的播放器"));
    }
  }catch(e){
    alert("无法打开文件：" + e);
  }
}

document.getElementById("url").addEventListener("keydown", e => { if(e.key === "Enter") analyze(); });
document.getElementById("url").addEventListener("input", e => detectSite(e.target.value));
loadStatus();
setInterval(poll, 1000);
</script>
</body>
</html>
'''


def render():
    """返回填好应用名和版本号的页面 HTML。"""
    return _PAGE.replace("__APP_NAME__", APP_NAME).replace("__VERSION__", VERSION)


HTML = render()