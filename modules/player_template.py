"""自定义 HTML 音乐播放器模板（唱片动画 + LRC 歌词同步 + 沉浸歌词模式）。

Python 侧只需将 __PLAYER_CONFIG__ 替换为 JSON 配置：{title, artist, url, lrc}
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
  .player{position:relative;border-radius:24px;padding:20px 22px;overflow:hidden;
    background:linear-gradient(135deg,#191640 0%,#2b2470 45%,#4c1d95 100%);
    box-shadow:0 18px 42px rgba(20,16,60,.55);}
  .player::before{content:"";position:absolute;inset:-45% -25% auto;height:75%;
    background:radial-gradient(closest-side,rgba(236,72,153,.32),transparent);pointer-events:none;}
  .head{position:relative;display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:12px;}
  .title{font-size:18px;font-weight:800;letter-spacing:.4px;white-space:nowrap;overflow:hidden;
    text-overflow:ellipsis;max-width:270px;}
  .artist{font-size:12px;color:#b9b3dc;margin-top:3px;}
  .mode-btn{flex:0 0 auto;font-size:12px;padding:6px 12px;border-radius:999px;cursor:pointer;
    border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.1);color:#efe9ff;transition:background .2s;}
  .mode-btn:hover{background:rgba(255,255,255,.2);}
  .stage{position:relative;display:flex;align-items:center;gap:18px;}
  .disc-wrap{flex:0 0 128px;display:flex;justify-content:center;}
  .disc{width:128px;height:128px;border-radius:50%;display:flex;align-items:center;justify-content:center;
    background:
      radial-gradient(circle at center,#0d0b26 0 24%,rgba(255,255,255,0) 25%),
      repeating-radial-gradient(circle at center,rgba(255,255,255,.09) 0 2px,transparent 2px 7px),
      conic-gradient(from 0deg,#7c3aed,#ec4899,#f59e0b,#38bdf8,#7c3aed);
    box-shadow:0 0 0 6px rgba(255,255,255,.07),0 12px 28px rgba(0,0,0,.4);
    animation:spin 10s linear infinite;animation-play-state:paused;}
  .disc.playing{animation-play-state:running;}
  .disc-core{width:42px;height:42px;border-radius:50%;font-size:20px;display:flex;align-items:center;
    justify-content:center;background:radial-gradient(circle at 30% 30%,#fdf4ff,#c084fc);
    box-shadow:0 0 14px rgba(236,72,153,.6);}
  @keyframes spin{to{transform:rotate(360deg);}}
  .lyrics-wrap{flex:1;min-width:0;height:190px;position:relative;overflow:hidden;
    -webkit-mask-image:linear-gradient(transparent 0,#000 20%,#000 80%,transparent 100%);
    mask-image:linear-gradient(transparent 0,#000 20%,#000 80%,transparent 100%);}
  .lyrics{position:relative;height:100%;overflow-y:auto;scrollbar-width:none;padding:76px 6px;
    scroll-behavior:smooth;}
  .lyrics::-webkit-scrollbar{display:none;}
  .line{padding:6px 4px;font-size:13.5px;line-height:1.55;text-align:center;color:rgba(232,226,255,.42);
    cursor:pointer;transition:color .25s,font-size .25s,transform .25s;}
  .line.active{color:#fff;font-size:16px;font-weight:800;transform:scale(1.04);
    text-shadow:0 0 18px rgba(236,72,153,.75);}
  .lyrics-empty{display:flex;height:100%;align-items:center;justify-content:center;flex-direction:column;
    gap:6px;font-size:13px;color:#b9b3dc;text-align:center;padding:0 10px;line-height:1.6;}
  .controls{position:relative;margin-top:12px;}
  .progress-row{display:flex;align-items:center;gap:10px;font-size:11px;color:#b9b3dc;}
  .progress-row span{flex:0 0 36px;text-align:center;font-variant-numeric:tabular-nums;}
  input[type=range]{width:100%;accent-color:#ec4899;cursor:pointer;height:4px;}
  .btns{display:flex;align-items:center;justify-content:center;gap:12px;margin-top:10px;}
  .btn{border:none;outline:none;cursor:pointer;color:#fff;display:flex;align-items:center;
    justify-content:center;transition:transform .15s,background .2s;background:rgba(255,255,255,.13);}
  .btn:hover{transform:scale(1.08);background:rgba(255,255,255,.22);}
  .btn-main{width:50px;height:50px;border-radius:50%;font-size:19px;
    background:linear-gradient(135deg,#8b5cf6,#ec4899);box-shadow:0 8px 22px rgba(236,72,153,.5);}
  .btn-main:hover{background:linear-gradient(135deg,#9d74f8,#f45fb0);}
  .btn.pulse{animation:pulse 1.6s ease-in-out infinite;}
  @keyframes pulse{0%,100%{box-shadow:0 0 0 0 rgba(236,72,153,.55);}50%{box-shadow:0 0 0 12px rgba(236,72,153,0);}}
  .btn-ghost{width:36px;height:36px;border-radius:50%;font-size:14px;}
  .btn-ghost.on{background:rgba(236,72,153,.45);}
  .vol{display:flex;align-items:center;gap:6px;margin-left:6px;font-size:13px;}
  .vol input{width:64px;}
  .hint{min-height:16px;margin-top:8px;font-size:11px;color:#b9b3dc;text-align:center;}
  /* 沉浸歌词模式 */
  .player.immersive .disc-wrap{display:none;}
  .player.immersive .lyrics-wrap{height:252px;}
  .player.immersive .lyrics{padding:112px 6px;}
  .player.immersive .line{font-size:15px;padding:9px 4px;}
  .player.immersive .line.active{font-size:20px;}
</style>
</head>
<body>
<div class="player" id="player">
  <div class="head">
    <div style="min-width:0;">
      <div class="title" id="title"></div>
      <div class="artist" id="artist"></div>
    </div>
    <button class="mode-btn" id="modeBtn" type="button">📖 歌词模式</button>
  </div>
  <div class="stage">
    <div class="disc-wrap"><div class="disc" id="disc"><div class="disc-core">🎵</div></div></div>
    <div class="lyrics-wrap">
      <div class="lyrics" id="lyrics"></div>
    </div>
  </div>
  <div class="controls">
    <div class="progress-row">
      <span id="cur">00:00</span>
      <input type="range" id="seek" min="0" max="1000" value="0">
      <span id="dur">00:00</span>
    </div>
    <div class="btns">
      <button class="btn btn-ghost" id="backBtn" type="button" title="后退 5 秒">↺</button>
      <button class="btn btn-main" id="playBtn" type="button" title="播放 / 暂停">▶</button>
      <button class="btn btn-ghost" id="fwdBtn" type="button" title="前进 5 秒">↻</button>
      <button class="btn btn-ghost" id="loopBtn" type="button" title="单曲循环">🔁</button>
      <div class="vol">🔊<input type="range" id="vol" min="0" max="1" step="0.01" value="0.8"></div>
    </div>
    <div class="hint" id="hint"></div>
  </div>
</div>
<audio id="audio" preload="auto"></audio>
<script>
(function () {
  var CFG = __PLAYER_CONFIG__;
  function $(id) { return document.getElementById(id); }
  var audio = $('audio'), player = $('player'), disc = $('disc'), playBtn = $('playBtn');
  var seek = $('seek'), cur = $('cur'), dur = $('dur'), lyricsEl = $('lyrics');
  var hint = $('hint'), modeBtn = $('modeBtn'), vol = $('vol'), loopBtn = $('loopBtn');

  $('title').textContent = CFG.title || '未知歌曲';
  $('artist').textContent = CFG.artist || '未知艺术家';

  // 解析音频地址：iframe(srcdoc) 内以父页面地址为基准
  function resolveUrl(path) {
    var base = document.baseURI || location.href;
    try { base = window.parent.location.href || base; } catch (e) {}
    try { return new URL(path, base).href; } catch (e) { return '/' + path; }
  }
  audio.src = resolveUrl(CFG.url);

  function fmt(s) {
    if (!isFinite(s) || s < 0) s = 0;
    var m = Math.floor(s / 60), sec = Math.floor(s % 60);
    return String(m).padStart(2, '0') + ':' + String(sec).padStart(2, '0');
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

  var lines = parseLrc(CFG.lrc || '');
  var hasTimeline = lines.length > 0 && lines[0].t !== null;
  var lineEls = [];
  var activeIdx = -1;

  function buildLyrics() {
    lyricsEl.innerHTML = '';
    lineEls = [];
    if (!lines.length) {
      var empty = document.createElement('div');
      empty.className = 'lyrics-empty';
      var t1 = document.createElement('div');
      t1.textContent = '🎼 暂无歌词';
      var t2 = document.createElement('div');
      t2.textContent = '上传同名 .lrc 文件即可解锁逐句同步';
      empty.appendChild(t1); empty.appendChild(t2);
      lyricsEl.appendChild(empty);
      return;
    }
    lines.forEach(function (line) {
      var el = document.createElement('div');
      el.className = 'line';
      el.textContent = line.text;
      if (line.t !== null) {
        el.addEventListener('click', function () {
          audio.currentTime = line.t;
          if (audio.paused) { audio.play().catch(function () {}); }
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
    if (!hasTimeline) return;
    var idx = -1;
    for (var i = 0; i < lines.length; i++) {
      if (t + 0.12 >= lines[i].t) idx = i; else break;
    }
    if (idx === activeIdx) return;
    activeIdx = idx;
    lineEls.forEach(function (el, i) { el.classList.toggle('active', i === idx); });
    centerActive();
  }

  // ---------- 播放控制 ----------
  function setPlayingUi(playing) {
    playBtn.textContent = playing ? '❚❚' : '▶';
    disc.classList.toggle('playing', playing);
    if (playing) playBtn.classList.remove('pulse');
  }

  function togglePlay() {
    if (audio.paused) {
      audio.play().catch(function () { hint.textContent = '点击 ▶ 开始播放'; });
    } else {
      audio.pause();
    }
  }

  playBtn.addEventListener('click', togglePlay);
  $('backBtn').addEventListener('click', function () {
    audio.currentTime = Math.max(0, audio.currentTime - 5);
  });
  $('fwdBtn').addEventListener('click', function () {
    if (isFinite(audio.duration)) audio.currentTime = Math.min(audio.duration, audio.currentTime + 5);
  });
  loopBtn.addEventListener('click', function () {
    audio.loop = !audio.loop;
    loopBtn.classList.toggle('on', audio.loop);
    hint.textContent = audio.loop ? '已开启单曲循环' : '';
  });
  vol.addEventListener('input', function () { audio.volume = parseFloat(vol.value); });
  audio.volume = parseFloat(vol.value);
  seek.addEventListener('input', function () {
    if (isFinite(audio.duration) && audio.duration > 0) {
      audio.currentTime = audio.duration * parseFloat(seek.value) / 1000;
    }
  });

  audio.addEventListener('play', function () { setPlayingUi(true); hint.textContent = ''; });
  audio.addEventListener('pause', function () { setPlayingUi(false); });
  audio.addEventListener('loadedmetadata', function () { dur.textContent = fmt(audio.duration); });
  audio.addEventListener('ended', function () { setPlayingUi(false); });
  audio.addEventListener('error', function () {
    hint.textContent = '⚠️ 音频加载失败，请刷新页面或检查静态资源服务是否开启';
  });

  function tick() {
    if (audio.duration && isFinite(audio.duration)) {
      if (document.activeElement !== seek) {
        seek.value = String(Math.round(audio.currentTime / audio.duration * 1000));
      }
      cur.textContent = fmt(audio.currentTime);
    }
    syncLyrics(audio.currentTime);
    requestAnimationFrame(tick);
  }

  // ---------- 沉浸歌词模式 ----------
  modeBtn.addEventListener('click', function () {
    var on = player.classList.toggle('immersive');
    modeBtn.textContent = on ? '🎵 唱片模式' : '📖 歌词模式';
    if (activeIdx >= 0) centerActive();
  });

  document.addEventListener('keydown', function (e) {
    if (e.code === 'Space') { e.preventDefault(); togglePlay(); }
  });

  buildLyrics();
  requestAnimationFrame(tick);

  // 载入后尝试自动播放；若被浏览器策略拦截则提示手动点击
  function tryPlay() {
    audio.play().catch(function () {
      setPlayingUi(false);
      playBtn.classList.add('pulse');
      hint.textContent = '点击 ▶ 开始播放';
    });
  }
  if (audio.readyState >= 2) tryPlay();
  else audio.addEventListener('canplay', tryPlay, { once: true });
})();
</script>
</body>
</html>
"""
