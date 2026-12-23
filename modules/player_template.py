"""自定义 HTML 歌单播放器模板。

功能：播放列表抽屉 / 上一首下一首 / 随机 / 循环三态 / 睡眠定时 / 进度音量 /
LRC 逐句同步 + 点击跳转 + 沉浸歌词 / 均衡器动画 / 主题色随歌切换 / 键盘快捷键。

Python 侧将 __PLAYER_CONFIG__ 替换为 JSON：
{"tracks": [{id,title,artist,url,lrc,accent,mood,fav}], "start": <song_id>, "autoplay": bool}
"""

PLAYER_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  *{box-sizing:border-box;margin:0;padding:0;}
  html,body{background:transparent;}
  body{font-family:"PingFang SC","Microsoft YaHei","Segoe UI",sans-serif;color:#f5f3ff;}
  button{font-family:inherit;}
  .player{--accent:#8b5cf6;--accent-soft:rgba(139,92,246,.4);--accent-faint:rgba(139,92,246,.18);
    position:relative;border-radius:24px;padding:18px 20px 16px;overflow:hidden;
    background:linear-gradient(155deg,#141130 0%,#1c1648 52%,#251a5c 100%);
    box-shadow:0 18px 42px rgba(10,8,40,.55),inset 0 0 0 1px rgba(255,255,255,.06);
    transition:box-shadow .4s;}
  .aurora{position:absolute;border-radius:50%;filter:blur(46px);pointer-events:none;transition:background .8s;}
  .a1{width:260px;height:260px;top:-130px;right:-70px;background:var(--accent-soft);opacity:.75;
    animation:float1 9s ease-in-out infinite alternate;}
  .a2{width:220px;height:220px;bottom:-120px;left:-60px;background:rgba(236,72,153,.22);
    animation:float2 12s ease-in-out infinite alternate;}
  @keyframes float1{to{transform:translate(-26px,20px) scale(1.12);}}
  @keyframes float2{to{transform:translate(24px,-18px) scale(1.1);}}
  .head{position:relative;display:flex;align-items:center;gap:10px;margin-bottom:10px;}
  .icon-btn{flex:0 0 auto;width:34px;height:34px;border-radius:12px;border:1px solid rgba(255,255,255,.14);
    background:rgba(255,255,255,.08);color:#efe9ff;font-size:15px;cursor:pointer;
    display:flex;align-items:center;justify-content:center;transition:background .2s,transform .15s;}
  .icon-btn:hover{background:rgba(255,255,255,.2);transform:translateY(-1px);}
  .meta{flex:1;min-width:0;}
  .title{font-size:17px;font-weight:800;letter-spacing:.3px;white-space:nowrap;overflow:hidden;
    text-overflow:ellipsis;}
  .artist-row{display:flex;align-items:center;gap:8px;margin-top:2px;min-width:0;}
  .artist{font-size:12px;color:#b9b3dc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
  .mood-pill{flex:0 0 auto;font-size:10px;padding:2px 8px;border-radius:999px;background:var(--accent-faint);
    color:#fff;border:1px solid var(--accent-soft);white-space:nowrap;transition:background .4s;}
  .head-right{flex:0 0 auto;display:flex;align-items:center;gap:8px;}
  .eq{display:flex;align-items:flex-end;gap:2px;height:16px;}
  .eq i{display:block;width:3px;height:100%;border-radius:2px;background:var(--accent);transform-origin:bottom;
    transform:scaleY(.3);opacity:.45;animation:eqbounce .9s ease-in-out infinite;
    animation-play-state:paused;transition:background .4s;}
  .eq.playing i{animation-play-state:running;opacity:1;}
  .eq i:nth-child(2){animation-delay:.14s;}
  .eq i:nth-child(3){animation-delay:.28s;}
  .eq i:nth-child(4){animation-delay:.42s;}
  .eq i:nth-child(5){animation-delay:.56s;}
  @keyframes eqbounce{0%,100%{transform:scaleY(.3);}50%{transform:scaleY(1);}}
  .stage{position:relative;display:flex;align-items:center;gap:16px;}
  .disc-wrap{flex:0 0 118px;display:flex;justify-content:center;}
  .disc{width:118px;height:118px;border-radius:50%;display:flex;align-items:center;justify-content:center;
    cursor:pointer;
    background:
      radial-gradient(circle at center,#0d0b26 0 24%,rgba(255,255,255,0) 25%),
      repeating-radial-gradient(circle at center,rgba(255,255,255,.09) 0 2px,transparent 2px 7px),
      conic-gradient(from 0deg,var(--accent),#ec4899,#38bdf8,var(--accent));
    box-shadow:0 0 0 6px rgba(255,255,255,.06),0 14px 30px rgba(0,0,0,.45),0 0 32px var(--accent-soft);
    animation:spin 11s linear infinite;animation-play-state:paused;transition:box-shadow .4s;}
  .disc.playing{animation-play-state:running;}
  .disc-core{width:40px;height:40px;border-radius:50%;font-size:19px;display:flex;align-items:center;
    justify-content:center;background:radial-gradient(circle at 32% 30%,#fff,var(--accent));
    box-shadow:0 0 14px var(--accent-soft);}
  @keyframes spin{to{transform:rotate(360deg);}}
  .lyrics-wrap{flex:1;min-width:0;height:190px;position:relative;overflow:hidden;
    -webkit-mask-image:linear-gradient(transparent 0,#000 18%,#000 82%,transparent 100%);
    mask-image:linear-gradient(transparent 0,#000 18%,#000 82%,transparent 100%);}
  .lyrics{position:relative;height:100%;overflow-y:auto;scrollbar-width:none;padding:76px 6px;
    scroll-behavior:smooth;}
  .lyrics::-webkit-scrollbar{display:none;}
  .line{padding:6px 4px;font-size:13.5px;line-height:1.55;text-align:center;color:rgba(232,226,255,.42);
    transition:color .25s,font-size .25s,transform .25s;border-radius:8px;}
  .line.timed{cursor:pointer;}
  .line.timed:hover{color:rgba(255,255,255,.85);}
  .line.plain{font-size:14px;color:rgba(240,236,255,.88);}
  .line.active{color:#fff;font-size:16px;font-weight:800;transform:scale(1.04);
    text-shadow:0 0 18px var(--accent);}
  .lyrics-empty{display:flex;height:100%;align-items:center;justify-content:center;flex-direction:column;
    gap:6px;font-size:13px;color:#b9b3dc;text-align:center;padding:0 10px;line-height:1.6;}
  .controls{position:relative;margin-top:10px;}
  .progress-row{display:flex;align-items:center;gap:10px;font-size:11px;color:#b9b3dc;}
  .progress-row span{flex:0 0 36px;text-align:center;font-variant-numeric:tabular-nums;}
  input[type=range]{width:100%;accent-color:var(--accent);cursor:pointer;height:4px;}
  .btns{display:flex;align-items:center;justify-content:center;gap:8px;margin-top:10px;}
  .btn{border:none;outline:none;cursor:pointer;color:#fff;display:flex;align-items:center;
    justify-content:center;transition:transform .15s,background .2s,box-shadow .2s;
    background:rgba(255,255,255,.11);}
  .btn:hover{transform:scale(1.08);background:rgba(255,255,255,.22);}
  .btn-ghost{width:36px;height:36px;border-radius:50%;font-size:14px;}
  .btn-ghost.on{background:var(--accent-faint);box-shadow:inset 0 0 0 1px var(--accent-soft);}
  .btn-ghost.dim{opacity:.5;}
  .btn-timer{width:auto;min-width:36px;padding:0 9px;border-radius:999px;font-size:11px;
    white-space:nowrap;font-variant-numeric:tabular-nums;}
  .btn-main{width:52px;height:52px;border-radius:50%;font-size:19px;
    background:linear-gradient(135deg,var(--accent),#ec4899);box-shadow:0 8px 22px var(--accent-soft);}
  .btn-main:hover{filter:brightness(1.08);transform:scale(1.06);}
  .btn.pulse{animation:pulse 1.6s ease-in-out infinite;}
  @keyframes pulse{0%,100%{box-shadow:0 0 0 0 var(--accent-soft);}50%{box-shadow:0 0 0 12px rgba(139,92,246,0);}}
  .vol{display:flex;align-items:center;gap:5px;margin-left:2px;font-size:12px;color:#cfc8f5;}
  .vol input{width:66px;}
  .foot{position:relative;display:flex;align-items:center;justify-content:space-between;gap:8px;
    margin-top:8px;font-size:11px;color:#b9b3dc;}
  .pos{flex:0 0 auto;font-variant-numeric:tabular-nums;opacity:.9;}
  .hint{flex:1;text-align:right;min-height:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
  /* 沉浸歌词模式 */
  .player.immersive .disc-wrap{display:none;}
  .player.immersive .lyrics-wrap{height:298px;}
  .player.immersive .lyrics{padding:118px 6px;}
  .player.immersive .line{font-size:15px;padding:8px 4px;}
  .player.immersive .line.active{font-size:20px;}
  /* 播放列表抽屉 */
  .list-drawer{position:absolute;inset:0;z-index:5;display:flex;flex-direction:column;padding:14px 16px 12px;
    background:linear-gradient(165deg,#110d2e,#1c154a);border-radius:24px;
    transform:translateY(103%);transition:transform .38s cubic-bezier(.22,.9,.3,1);}
  .player.show-list .list-drawer{transform:translateY(0);}
  .drawer-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;}
  .drawer-title{font-size:15px;font-weight:800;letter-spacing:.3px;}
  .drawer-title span{font-size:12px;color:#b9b3dc;font-weight:500;}
  .playlist{flex:1;overflow-y:auto;display:flex;flex-direction:column;gap:4px;padding-right:2px;
    scrollbar-width:thin;}
  .playlist::-webkit-scrollbar{width:5px;}
  .playlist::-webkit-scrollbar-thumb{background:rgba(255,255,255,.16);border-radius:3px;}
  .pl-item{display:flex;align-items:center;gap:10px;width:100%;padding:8px 10px;border:none;border-radius:12px;
    background:transparent;color:inherit;cursor:pointer;text-align:left;transition:background .2s,transform .15s;}
  .pl-item:hover{background:rgba(255,255,255,.08);transform:translateX(2px);}
  .pl-item.active{background:var(--accent-faint);box-shadow:inset 2px 0 0 var(--accent);}
  .pl-dot{flex:0 0 8px;width:8px;height:8px;border-radius:50%;}
  .pl-idx{flex:0 0 22px;font-size:11px;color:#9a94c2;font-variant-numeric:tabular-nums;}
  .pl-item.active .pl-idx{color:var(--accent);font-weight:700;}
  .pl-info{flex:1;min-width:0;display:flex;flex-direction:column;gap:1px;}
  .pl-name{font-size:13px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
  .pl-artist{font-size:11px;color:#a9a3cf;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
  @media (max-width:430px){
    .vol input{width:44px;}
    .btns{gap:5px;}
    .btn-ghost{width:32px;height:32px;}
  }
</style>
</head>
<body>
<div class="player" id="player">
  <div class="aurora a1"></div>
  <div class="aurora a2"></div>
  <div class="head">
    <button class="icon-btn" id="listBtn" type="button" title="播放列表">☰</button>
    <div class="meta">
      <div class="title" id="title">—</div>
      <div class="artist-row">
        <span class="artist" id="artist"></span>
        <span class="mood-pill" id="moodPill"></span>
      </div>
    </div>
    <div class="head-right">
      <div class="eq" id="eq"><i></i><i></i><i></i><i></i><i></i></div>
      <button class="icon-btn" id="modeBtn" type="button" title="沉浸歌词模式">📖</button>
    </div>
  </div>
  <div class="stage">
    <div class="disc-wrap"><div class="disc" id="disc" title="点击播放 / 暂停"><div class="disc-core" id="discCore">🎵</div></div></div>
    <div class="lyrics-wrap"><div class="lyrics" id="lyrics"></div></div>
  </div>
  <div class="controls">
    <div class="progress-row">
      <span id="cur">00:00</span>
      <input type="range" id="seek" min="0" max="1000" value="0" aria-label="播放进度">
      <span id="dur">00:00</span>
    </div>
    <div class="btns">
      <button class="btn btn-ghost" id="shuffleBtn" type="button" title="随机播放">🔀</button>
      <button class="btn btn-ghost" id="prevBtn" type="button" title="上一首">⏮</button>
      <button class="btn btn-main" id="playBtn" type="button" title="播放 / 暂停">▶</button>
      <button class="btn btn-ghost" id="nextBtn" type="button" title="下一首">⏭</button>
      <button class="btn btn-ghost" id="repeatBtn" type="button" title="循环：列表循环">🔁</button>
      <button class="btn btn-ghost btn-timer" id="timerBtn" type="button" title="睡眠定时">⏱</button>
      <div class="vol">🔊<input type="range" id="vol" min="0" max="1" step="0.01" value="0.8" aria-label="音量"></div>
    </div>
    <div class="foot">
      <span class="pos" id="pos"></span>
      <span class="hint" id="hint"></span>
    </div>
  </div>
  <div class="list-drawer" id="listDrawer">
    <div class="drawer-head">
      <div class="drawer-title">🎶 播放列表 <span id="trackCount"></span></div>
      <button class="icon-btn" id="listClose" type="button" title="关闭">✕</button>
    </div>
    <div class="playlist" id="playlist"></div>
  </div>
</div>
<audio id="audio" preload="metadata"></audio>
<script>
(function () {
  var CFG = __PLAYER_CONFIG__;
  var MOOD = {
    night: '🌙 深夜', focus: '📚 专注', morning: '☀️ 清晨', sleep: '💤 晚安',
    healing: '💗 治愈', energy: '⚡ 活力', fun: '🎈 玩趣', upload: '🎤 自选',
    online: '🌐 在线', chill: '✨ 随性'
  };
  var TRACKS = (CFG && CFG.tracks) ? CFG.tracks : [];
  var DEFAULT_HINT = '空格 播放/暂停 · ←/→ 切歌 · 点击歌词跳转';
  var REPEAT_ORDER = ['all', 'one', 'off'];
  var TIMER_STEPS = [0, 15, 30, 60];

  function $(id) { return document.getElementById(id); }
  var audio = $('audio'), player = $('player'), disc = $('disc'), playBtn = $('playBtn');
  var seek = $('seek'), cur = $('cur'), dur = $('dur'), lyricsEl = $('lyrics');
  var hint = $('hint'), modeBtn = $('modeBtn'), vol = $('vol'), repeatBtn = $('repeatBtn');
  var shuffleBtn = $('shuffleBtn'), timerBtn = $('timerBtn'), eq = $('eq');
  var playlistEl = $('playlist'), listBtn = $('listBtn'), listClose = $('listClose');
  var titleEl = $('title'), artistEl = $('artist'), moodEl = $('moodPill');
  var posEl = $('pos'), discCore = $('discCore');

  var curIdx = 0, shuffle = false, repeat = 'all', sleepUntil = 0, timerIdx = 0;
  var lines = [], lineEls = [], activeIdx = -1, timeline = false;
  var hintTimer = null;

  // 解析音频地址：iframe(srcdoc) 内以父页面地址为基准
  function resolveUrl(path) {
    var base = document.baseURI || location.href;
    try { base = window.parent.location.href || base; } catch (e) {}
    try { return new URL(path, base).href; } catch (e) { return '/' + path; }
  }

  function fmt(s) {
    if (!isFinite(s) || s < 0) s = 0;
    var m = Math.floor(s / 60), sec = Math.floor(s % 60);
    return String(m).padStart(2, '0') + ':' + String(sec).padStart(2, '0');
  }

  function rgba(hex, a) {
    var h = String(hex || '#8b5cf6').replace('#', '');
    if (h.length === 3) h = h.replace(/(.)/g, '$1$1');
    var n = parseInt(h, 16);
    if (isNaN(n)) return 'rgba(139,92,246,' + a + ')';
    return 'rgba(' + ((n >> 16) & 255) + ',' + ((n >> 8) & 255) + ',' + (n & 255) + ',' + a + ')';
  }

  function setHint(text, sticky) {
    if (hintTimer) { clearTimeout(hintTimer); hintTimer = null; }
    hint.textContent = text || DEFAULT_HINT;
    if (text && !sticky) {
      hintTimer = setTimeout(function () { hint.textContent = DEFAULT_HINT; }, 3200);
    }
  }

  // ---------- LRC 解析 ----------
  function parseLrc(text) {
    var timed = [], plain = [];
    (text || '').split(/\r?\n/).forEach(function (raw) {
      var line = raw.trim();
      if (!line) return;
      if (/^\[(ti|ar|al|by|offset|re|ve|au):/i.test(line)) return;
      var timeRe = /\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]/g;
      var times = [], m, last = 0;
      while ((m = timeRe.exec(line)) !== null) {
        var frac = m[3] ? parseInt(m[3].padEnd(3, '0').slice(0, 3), 10) / 1000 : 0;
        times.push(parseInt(m[1], 10) * 60 + parseInt(m[2], 10) + frac);
        last = timeRe.lastIndex;
      }
      var content = line.slice(last).trim();
      if (times.length) {
        if (content) times.forEach(function (t) { timed.push({ t: t, text: content }); });
      } else if (line.charAt(0) !== '[') {
        plain.push({ t: null, text: line });
      }
    });
    timed.sort(function (a, b) { return a.t - b.t; });
    return timed.length ? timed : plain;
  }

  function buildLyrics() {
    lyricsEl.innerHTML = '';
    lineEls = [];
    activeIdx = -1;
    lyricsEl.scrollTop = 0;
    if (!lines.length) {
      var empty = document.createElement('div');
      empty.className = 'lyrics-empty';
      var t1 = document.createElement('div');
      t1.textContent = '🎼 这首暂无歌词';
      var t2 = document.createElement('div');
      t2.textContent = '安静享受旋律吧 ✨';
      empty.appendChild(t1); empty.appendChild(t2);
      lyricsEl.appendChild(empty);
      return;
    }
    lines.forEach(function (line) {
      var el = document.createElement('div');
      el.className = 'line' + (line.t === null ? ' plain' : ' timed');
      el.textContent = line.text;
      if (line.t !== null) {
        el.addEventListener('click', function () {
          audio.currentTime = line.t;
          if (audio.paused) { tryPlay(); }
        });
      }
      lyricsEl.appendChild(el);
      lineEls.push(el);
    });
  }

  function centerActive() {
    var el = lineEls[activeIdx];
    if (!el) return;
    var top = el.offsetTop - lyricsEl.clientHeight / 2 + el.clientHeight / 2;
    lyricsEl.scrollTo({ top: Math.max(top, 0), behavior: 'smooth' });
  }

  function syncLyrics(t) {
    if (!timeline) return;
    var idx = -1;
    for (var i = 0; i < lines.length; i++) {
      if (t + 0.12 >= lines[i].t) idx = i; else break;
    }
    if (idx === activeIdx) return;
    activeIdx = idx;
    lineEls.forEach(function (el, i) { el.classList.toggle('active', i === idx); });
    centerActive();
  }

  // ---------- 播放列表 ----------
  function renderPlaylist() {
    playlistEl.innerHTML = '';
    $('trackCount').textContent = TRACKS.length ? '(' + TRACKS.length + ')' : '';
    TRACKS.forEach(function (t, i) {
      var row = document.createElement('button');
      row.type = 'button';
      row.className = 'pl-item';
      var dot = document.createElement('span');
      dot.className = 'pl-dot';
      dot.style.background = t.accent || '#8b5cf6';
      dot.style.boxShadow = '0 0 8px ' + (t.accent || '#8b5cf6');
      var idx = document.createElement('span');
      idx.className = 'pl-idx';
      idx.textContent = String(i + 1).padStart(2, '0');
      var info = document.createElement('span');
      info.className = 'pl-info';
      var nm = document.createElement('span');
      nm.className = 'pl-name';
      nm.textContent = t.title || '未知歌曲';
      var ar = document.createElement('span');
      ar.className = 'pl-artist';
      ar.textContent = (MOOD[t.mood] || '✨ 随性') + ' · ' + (t.artist || '未知艺术家');
      info.appendChild(nm); info.appendChild(ar);
      row.appendChild(dot); row.appendChild(idx); row.appendChild(info);
      row.addEventListener('click', function () {
        player.classList.remove('show-list');
        loadTrack(i, true);
      });
      playlistEl.appendChild(row);
    });
  }

  function updatePlaylistActive() {
    var rows = playlistEl.children;
    for (var i = 0; i < rows.length; i++) {
      var on = i === curIdx;
      rows[i].classList.toggle('active', on);
      var idxEl = rows[i].querySelector('.pl-idx');
      if (idxEl) idxEl.textContent = on ? '♪' : String(i + 1).padStart(2, '0');
    }
  }

  // ---------- 播放控制 ----------
  function setPlayingUi(playing) {
    playBtn.textContent = playing ? '❚❚' : '▶';
    disc.classList.toggle('playing', playing);
    eq.classList.toggle('playing', playing);
    if (playing) playBtn.classList.remove('pulse');
  }

  function applyTheme(t) {
    var accent = t.accent || '#8b5cf6';
    player.style.setProperty('--accent', accent);
    player.style.setProperty('--accent-soft', rgba(accent, 0.4));
    player.style.setProperty('--accent-faint', rgba(accent, 0.18));
  }

  function tryPlay() {
    var p;
    try { p = audio.play(); } catch (e) { p = null; }
    if (p && p.catch) {
      p.catch(function () {
        setPlayingUi(false);
        playBtn.classList.add('pulse');
        setHint('点击 ▶ 开始播放', true);
      });
    }
  }

  function togglePlay() {
    if (!TRACKS.length) return;
    if (audio.paused) {
      if (audio.src) tryPlay(); else loadTrack(curIdx, true);
    } else {
      audio.pause();
    }
  }

  function loadTrack(idx, play) {
    if (!TRACKS.length) return;
    curIdx = ((idx % TRACKS.length) + TRACKS.length) % TRACKS.length;
    var t = TRACKS[curIdx];
    titleEl.textContent = t.title || '未知歌曲';
    artistEl.textContent = t.artist || '未知艺术家';
    moodEl.textContent = MOOD[t.mood] || '✨ 随性';
    discCore.textContent = (MOOD[t.mood] || '🎵').split(' ')[0];
    posEl.textContent = (curIdx + 1) + ' / ' + TRACKS.length;
    applyTheme(t);
    audio.src = resolveUrl(t.url);
    audio.load();
    lines = parseLrc(t.lrc || '');
    timeline = lines.length > 0 && lines[0].t !== null;
    buildLyrics();
    updatePlaylistActive();
    cur.textContent = '00:00';
    dur.textContent = '00:00';
    seek.value = '0';
    setPlayingUi(false);
    if (play) tryPlay();
  }

  function pickShuffle() {
    var n = curIdx;
    if (TRACKS.length > 1) {
      do { n = Math.floor(Math.random() * TRACKS.length); } while (n === curIdx);
    }
    return n;
  }

  playBtn.addEventListener('click', togglePlay);
  disc.addEventListener('click', togglePlay);

  $('prevBtn').addEventListener('click', function () {
    if (!TRACKS.length) return;
    if (audio.currentTime > 3 || TRACKS.length === 1) {
      audio.currentTime = 0;
      if (audio.paused) tryPlay();
      return;
    }
    var n = shuffle ? pickShuffle() : (curIdx - 1 + TRACKS.length) % TRACKS.length;
    loadTrack(n, true);
  });

  $('nextBtn').addEventListener('click', function () {
    if (!TRACKS.length) return;
    if (TRACKS.length === 1) {
      audio.currentTime = 0;
      tryPlay();
      return;
    }
    var n = shuffle ? pickShuffle() : (curIdx + 1) % TRACKS.length;
    loadTrack(n, true);
  });

  shuffleBtn.addEventListener('click', function () {
    shuffle = !shuffle;
    shuffleBtn.classList.toggle('on', shuffle);
    setHint(shuffle ? '随机播放已开启' : '随机播放已关闭');
  });

  function applyRepeatUi() {
    repeatBtn.textContent = repeat === 'one' ? '🔂' : '🔁';
    repeatBtn.classList.toggle('on', repeat !== 'off');
    repeatBtn.classList.toggle('dim', repeat === 'off');
    repeatBtn.title = repeat === 'all' ? '循环：列表循环'
      : (repeat === 'one' ? '循环：单曲循环' : '循环：顺序播放（不循环）');
  }

  repeatBtn.addEventListener('click', function () {
    repeat = REPEAT_ORDER[(REPEAT_ORDER.indexOf(repeat) + 1) % REPEAT_ORDER.length];
    applyRepeatUi();
    setHint(repeat === 'all' ? '列表循环' : (repeat === 'one' ? '单曲循环' : '顺序播放（不循环）'));
  });

  timerBtn.addEventListener('click', function () {
    timerIdx = (timerIdx + 1) % TIMER_STEPS.length;
    var mins = TIMER_STEPS[timerIdx];
    if (!mins) {
      sleepUntil = 0;
      timerBtn.textContent = '⏱';
      timerBtn.classList.remove('on');
      timerBtn.title = '睡眠定时';
      setHint('睡眠定时已关闭');
      return;
    }
    sleepUntil = Date.now() + mins * 60000;
    timerBtn.textContent = '⏱ ' + mins + 'm';
    timerBtn.classList.add('on');
    timerBtn.title = '睡眠定时剩余 ' + mins + ':00';
    setHint('将在 ' + mins + ' 分钟后自动暂停播放');
  });

  function updateSleep() {
    if (!sleepUntil) return;
    var left = sleepUntil - Date.now();
    if (left <= 0) {
      sleepUntil = 0;
      timerIdx = 0;
      timerBtn.textContent = '⏱';
      timerBtn.classList.remove('on');
      timerBtn.title = '睡眠定时';
      if (!audio.paused) audio.pause();
      setHint('🌙 睡眠定时结束，已暂停播放', true);
      return;
    }
    var label = '⏱ ' + Math.ceil(left / 60000) + 'm';
    if (timerBtn.textContent !== label) timerBtn.textContent = label;
    var mm = Math.floor(left / 60000), ss = Math.floor((left % 60000) / 1000);
    timerBtn.title = '睡眠定时剩余 ' + mm + ':' + String(ss).padStart(2, '0');
  }

  vol.addEventListener('input', function () { audio.volume = parseFloat(vol.value); });
  audio.volume = parseFloat(vol.value);

  seek.addEventListener('input', function () {
    if (isFinite(audio.duration) && audio.duration > 0) {
      audio.currentTime = audio.duration * parseFloat(seek.value) / 1000;
    }
  });

  audio.addEventListener('play', function () {
    setPlayingUi(true);
    playBtn.classList.remove('pulse');
    setHint('');
  });
  audio.addEventListener('pause', function () { setPlayingUi(false); });
  audio.addEventListener('loadedmetadata', function () { dur.textContent = fmt(audio.duration); });
  audio.addEventListener('ended', function () {
    if (repeat === 'one') {
      audio.currentTime = 0;
      tryPlay();
      return;
    }
    if (TRACKS.length <= 1) {
      setPlayingUi(false);
      return;
    }
    if (shuffle) { loadTrack(pickShuffle(), true); return; }
    if (curIdx + 1 < TRACKS.length) { loadTrack(curIdx + 1, true); return; }
    if (repeat === 'all') { loadTrack(0, true); return; }
    setPlayingUi(false);
    setHint('播放列表已播完，点击 ▶ 重新播放', true);
  });
  audio.addEventListener('error', function () {
    setPlayingUi(false);
    setHint('⚠️ 音频加载失败，请刷新页面重试', true);
  });

  // ---------- 沉浸歌词 / 播放列表抽屉 ----------
  modeBtn.addEventListener('click', function () {
    var on = player.classList.toggle('immersive');
    modeBtn.textContent = on ? '🎵' : '📖';
    modeBtn.title = on ? '切回唱片模式' : '沉浸歌词模式';
    if (activeIdx >= 0) centerActive();
  });

  listBtn.addEventListener('click', function () {
    player.classList.toggle('show-list');
  });
  listClose.addEventListener('click', function () {
    player.classList.remove('show-list');
  });

  document.addEventListener('keydown', function (e) {
    var tag = (e.target && e.target.tagName) || '';
    if (tag === 'INPUT' || tag === 'TEXTAREA') return;
    if (e.code === 'Space') { e.preventDefault(); togglePlay(); }
    else if (e.code === 'ArrowRight') { $('nextBtn').click(); }
    else if (e.code === 'ArrowLeft') { $('prevBtn').click(); }
    else if (e.code === 'Escape') { player.classList.remove('show-list'); }
  });

  function tick() {
    if (audio.duration && isFinite(audio.duration)) {
      if (document.activeElement !== seek) {
        seek.value = String(Math.round(audio.currentTime / audio.duration * 1000));
      }
      cur.textContent = fmt(audio.currentTime);
    }
    syncLyrics(audio.currentTime);
    updateSleep();
    requestAnimationFrame(tick);
  }

  renderPlaylist();
  applyRepeatUi();
  setHint('');
  if (TRACKS.length) {
    var startIdx = 0;
    for (var i = 0; i < TRACKS.length; i++) {
      if (TRACKS[i].id === CFG.start) { startIdx = i; break; }
    }
    loadTrack(startIdx, !!CFG.autoplay);
  } else {
    titleEl.textContent = '曲库暂无歌曲';
    artistEl.textContent = '上传你喜欢的音乐吧';
  }
  requestAnimationFrame(tick);
})();
</script>
</body>
</html>
"""
