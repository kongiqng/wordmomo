"""AI 人声回复与语音输入：浏览器 Web Speech API（speechSynthesis 朗读 / SpeechRecognition 识别）。"""
from __future__ import annotations

import json
import re

# 清洗不适合朗读的内容：Markdown 符号、链接、emoji 等
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_URL_RE = re.compile(r"https?://\S+")
_EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]+")
_MD_CHARS_RE = re.compile(r"[`*_#>~|]+")


def clean_speech_text(text: str) -> str:
    """把 AI 回复清洗成适合朗读的纯文本（去掉 Markdown 符号 / 链接 / emoji）。"""
    t = str(text or "")
    t = _MD_LINK_RE.sub(r"\1", t)
    t = _URL_RE.sub("", t)
    t = _EMOJI_RE.sub(" ", t)
    t = _MD_CHARS_RE.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


# 声音偏好（浏览器 / 系统自带音色，按语音名称关键词匹配；cloned 为录音克隆的「我的音色」）
VOICE_OPTIONS: dict[str, str] = {
    "auto": "✨ 自动（推荐）",
    "female_soft": "👩 女声 · 温柔",
    "female_lively": "👧 女声 · 活泼",
    "male_calm": "👨 男声 · 沉稳",
    "en_natural": "🌍 英文 · 自然",
    "cloned": "🎙 我的音色（录音克隆）",
}


def normalize_voice_key(key: str | None) -> str:
    """非法 / 空音色偏好回退为 auto。"""
    return key if key in VOICE_OPTIONS else "auto"


VOICE_TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"></head>
<body>
<script>
(function () {
  var TEXT = __VOICE_TEXT__;
  var NONCE = "__VOICE_NONCE__";
  var VOICE_KEY = "__VOICE_KEY__";
  var RATE = __VOICE_RATE__;
  if (!TEXT) return;
  try {
    var synth = window.speechSynthesis;
    if (!synth) return;
    // 同一个 nonce 只朗读一次：页面 rerun / iframe 重建时不会重复读出
    var KEY = "wm_voice_nonce";
    try {
      if (window.localStorage && localStorage.getItem(KEY) === NONCE) return;
      if (window.localStorage) localStorage.setItem(KEY, NONCE);
    } catch (e) {}
    try { synth.cancel(); } catch (e) {}
    var utter = new SpeechSynthesisUtterance(TEXT);
    utter.lang = VOICE_KEY === "en_natural" ? "en-US" : "zh-CN";
    if (!(RATE >= 0.5 && RATE <= 2.0)) RATE = 1.02;
    utter.rate = RATE;
    utter.pitch = 1.05;
    var VOICE_PREFS = {
      auto: ["xiaoxiao", "xiaoyi", "yunxi", "yunyang", "huihui", "yaoyao", "kangkang"],
      female_soft: ["xiaoxiao", "huihui", "yaoyao", "tingting", "ting-ting", "mei-jia", "普通话", "female", "女"],
      female_lively: ["xiaoyi", "xiaohan", "xiaomeng", "xiaoxuan", "huihui"],
      male_calm: ["yunxi", "yunyang", "yunjian", "kangkang", "yunye", "male", "男"],
      en_natural: ["aria", "jenny", "sonia", "guy", "natural", "english"]
    };
    function pickVoice(key) {
      var list = synth.getVoices() || [];
      var isEn = key === "en_natural";
      var langRe = isEn ? /^en([-_]|$)/i : /^(zh|cmn)([-_]|$)/i;
      var pool = [];
      for (var i = 0; i < list.length; i++) {
        if (langRe.test(String(list[i].lang || ""))) pool.push(list[i]);
      }
      if (!pool.length) return null;
      var prefs = VOICE_PREFS[key] || VOICE_PREFS.auto;
      for (var p = 0; p < prefs.length; p++) {
        for (var k = 0; k < pool.length; k++) {
          if (String(pool[k].name || "").toLowerCase().indexOf(prefs[p]) >= 0) return pool[k];
        }
      }
      return pool[0];
    }
    function speakNow() {
      var chosen = pickVoice(VOICE_KEY);
      if (chosen) utter.voice = chosen;
      synth.speak(utter);
    }
    if ((synth.getVoices() || []).length) {
      speakNow();
    } else {
      // 语音列表可能异步加载：等 voiceschanged 再读，最多等 600ms
      var started = false;
      var go = function () { if (started) return; started = true; speakNow(); };
      try { synth.addEventListener("voiceschanged", go); } catch (e) {}
      setTimeout(go, 600);
    }
  } catch (e) {}
})();
</script>
</body>
</html>
"""


def build_voice_html(
    text: str,
    nonce: str | int = "",
    voice_key: str = "auto",
    rate: float = 1.0,
) -> str:
    """构建朗读组件 HTML；text 清洗后为空时返回空壳（占位以保持 iframe 稳定）。"""
    clean = clean_speech_text(text)
    try:
        r = float(rate)
    except (TypeError, ValueError):
        r = 1.0
    if not (0.5 <= r <= 2.0):
        r = 1.0
    payload = (
        json.dumps(clean, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    return (
        VOICE_TEMPLATE.replace("__VOICE_TEXT__", payload)
        .replace("__VOICE_NONCE__", str(nonce or ""))
        .replace("__VOICE_KEY__", normalize_voice_key(voice_key))
        .replace("__VOICE_RATE__", f"{r:.2f}")
    )


# ---------------------------------------------------------------------------
# 🎙 克隆音色朗读：硅基流动 TTS 合成好的 mp3，用常驻小播放条播放
# ---------------------------------------------------------------------------

CLONE_AUDIO_TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<style>
  html, body { margin: 0; padding: 0; background: transparent; overflow: hidden; }
  .bar {
    display: flex; align-items: center; gap: 10px;
    padding: 5px 8px; border-radius: 12px;
    background: rgba(139,92,246,.10);
    border: 1px solid rgba(139,92,246,.22);
    font-family: "Source Sans Pro", "Microsoft YaHei", sans-serif;
    color: #cfc8f5; font-size: 12px;
  }
  .pbtn {
    display: inline-flex; align-items: center; gap: 6px;
    border: none; cursor: pointer; white-space: nowrap;
    padding: 6px 12px; border-radius: 10px; color: #fff; font-size: 13px;
    background: linear-gradient(135deg, #8b5cf6, #ec4899);
    transition: transform .15s ease, box-shadow .2s ease;
  }
  .pbtn:hover { transform: translateY(-1px); box-shadow: 0 6px 16px rgba(139,92,246,.35); }
  .pbtn:disabled { opacity: .5; cursor: default; }
  .st { flex: 1; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
  .st.err { color: #fda4af; }
</style>
</head>
<body>
<div class="bar">
  <button class="pbtn" id="pbtn" type="button">🔊 播放</button>
  <span class="st" id="st">AI 语音回复已就绪</span>
</div>
<audio id="au" preload="auto"></audio>
<script>
(function () {
  var SRC = __VOICE_AUDIO__;
  var NONCE = "__VOICE_NONCE__";
  var au = document.getElementById('au');
  var btn = document.getElementById('pbtn');
  var st = document.getElementById('st');
  function setBtn(label) { btn.textContent = label; }
  function setSt(text, isErr) { st.textContent = text; st.className = 'st' + (isErr ? ' err' : ''); }
  if (!SRC) {
    btn.disabled = true; setSt('暂无语音回复'); return;
  }
  au.src = SRC;
  function syncBtn() { setBtn(au.paused ? '🔊 播放' : '⏸ 暂停'); }
  btn.addEventListener('click', function () {
    if (au.paused) {
      au.play().catch(function () { setSt('播放失败，请再点一次', true); });
    } else {
      au.pause();
    }
  });
  au.addEventListener('play', function () { syncBtn(); setSt('🔊 正在用你的音色朗读…'); });
  au.addEventListener('pause', function () {
    syncBtn();
    if (!au.ended) setSt('⏸ 已暂停，点「播放」继续');
  });
  au.addEventListener('ended', function () { setBtn('🔊 重听'); setSt('✅ 朗读完毕，点「重听」再放一遍'); });
  au.addEventListener('error', function () { syncBtn(); setSt('音频播放失败，请重新发送消息再试', true); });
  // 同一个 nonce 只自动播放一次：rerun / iframe 重建时不重复出声
  var last = '';
  try {
    last = localStorage.getItem('wm_voice_nonce') || '';
    localStorage.setItem('wm_voice_nonce', NONCE);
  } catch (e) {}
  if (last !== NONCE && NONCE) {
    au.play().then(syncBtn).catch(function () {
      syncBtn();
      setSt('点击「播放」收听 AI 语音回复');
    });
  } else {
    syncBtn();
    setSt('AI 语音回复已就绪，点击播放');
  }
})();
</script>
</body>
</html>
"""


def build_audio_reply_html(audio_b64: str, nonce: str | int = "") -> str:
    """构建克隆音色朗读条 HTML（audio_b64 为 mp3 的 base64；nonce 相同不重复自动播放）。"""
    src = f"data:audio/mpeg;base64,{audio_b64}" if audio_b64 else ""
    payload = json.dumps(src).replace("<", "\\u003c").replace(">", "\\u003e")
    return CLONE_AUDIO_TEMPLATE.replace("__VOICE_AUDIO__", payload).replace(
        "__VOICE_NONCE__", str(nonce or "")
    )


# ---------------------------------------------------------------------------
# 🎤 语音输入：浏览器 SpeechRecognition 识别 → 自动填入 Streamlit 聊天输入框
# ---------------------------------------------------------------------------

MIC_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<style>
  html, body { margin: 0; padding: 0; background: transparent; }
  .bar {
    display: flex; align-items: center; gap: 10px;
    padding: 5px 8px; border-radius: 12px;
    background: rgba(139,92,246,.10);
    border: 1px solid rgba(139,92,246,.22);
    font-family: "Source Sans Pro", "Microsoft YaHei", sans-serif;
    color: #cfc8f5; font-size: 12px;
  }
  .mic-btn {
    display: inline-flex; align-items: center; gap: 6px;
    border: none; cursor: pointer; white-space: nowrap;
    padding: 6px 12px; border-radius: 10px; color: #fff; font-size: 13px;
    background: linear-gradient(135deg, #8b5cf6, #ec4899);
    transition: transform .15s ease, box-shadow .2s ease;
  }
  .mic-btn:hover { transform: translateY(-1px); box-shadow: 0 6px 16px rgba(139,92,246,.35); }
  .mic-btn.rec { animation: micPulse 1.2s ease-in-out infinite; }
  @keyframes micPulse { 50% { box-shadow: 0 0 0 6px rgba(236,72,153,.22); } }
  .status { flex: 1; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
  .status.err { color: #fda4af; }
  .auto { display: inline-flex; align-items: center; gap: 4px; white-space: nowrap; cursor: pointer; user-select: none; }
</style>
</head>
<body>
<div class="bar">
  <button class="mic-btn" id="micBtn" type="button">🎤 语音输入</button>
  <span class="status" id="status">点一下开始说话，识别结果会自动填进聊天输入框</span>
  <label class="auto"><input type="checkbox" id="autoSend"> 自动发送</label>
</div>
<script>
(function () {
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  var btn = document.getElementById('micBtn');
  var statusEl = document.getElementById('status');
  var autoEl = document.getElementById('autoSend');
  var rec = null, listening = false, finalText = '';

  function setStatus(text, isErr) {
    statusEl.textContent = text;
    statusEl.className = 'status' + (isErr ? ' err' : '');
  }
  function resetBtn() {
    listening = false;
    btn.textContent = '🎤 语音输入';
    btn.classList.remove('rec');
  }

  // 找到 Streamlit 聊天输入框（React 受控组件：需用原生 setter + input 事件）
  function findInput() {
    try {
      var doc = window.parent.document;
      return (
        doc.querySelector('textarea[data-testid="stChatInputTextArea"]') ||
        doc.querySelector('[data-testid="stChatInput"] textarea') ||
        null
      );
    } catch (e) { return null; }
  }

  function fillInput(text) {
    var ta = findInput();
    if (!ta) return false;
    try {
      var win = window.parent;
      var proto = win.HTMLTextAreaElement && win.HTMLTextAreaElement.prototype;
      var desc = proto ? Object.getOwnPropertyDescriptor(proto, 'value') : null;
      if (desc && desc.set) desc.set.call(ta, text); else ta.value = text;
      var Ev = win.Event || Event;
      ta.dispatchEvent(new Ev('input', { bubbles: true }));
      try { ta.focus(); } catch (e2) {}
      return true;
    } catch (e) { return false; }
  }

  function clickSend() {
    try {
      var doc = window.parent.document;
      var sendBtn = doc.querySelector('[data-testid="stChatInputSubmitButton"]');
      if (sendBtn && !sendBtn.disabled) { sendBtn.click(); return true; }
      var ta = findInput();
      if (ta) {
        var win = window.parent;
        var KE = win.KeyboardEvent || KeyboardEvent;
        ta.dispatchEvent(new KE('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true }));
        return true;
      }
    } catch (e) {}
    return false;
  }

  if (!SR) {
    setStatus('当前浏览器不支持语音识别，请用 Chrome 或 Edge 打开', true);
    btn.disabled = true;
    btn.style.opacity = 0.6;
    return;
  }

  btn.addEventListener('click', function () {
    if (listening && rec) { try { rec.stop(); } catch (e) {} return; }
    try {
      rec = new SR();
      rec.lang = 'zh-CN';
      rec.interimResults = true;
      rec.continuous = false;
      rec.maxAlternatives = 1;
      finalText = '';
      rec.onstart = function () {
        listening = true;
        btn.textContent = '⏹ 停止';
        btn.classList.add('rec');
        setStatus('正在聆听，请说话…', false);
      };
      rec.onresult = function (ev) {
        var interim = '';
        for (var i = ev.resultIndex; i < ev.results.length; i++) {
          var r = ev.results[i];
          var t = r[0] ? r[0].transcript : '';
          if (r.isFinal) finalText += t; else interim += t;
        }
        var shown = (finalText + interim).trim();
        if (shown) setStatus('🗣 ' + shown, false);
      };
      rec.onerror = function (ev) {
        resetBtn();
        finalText = '';
        var map = {
          'not-allowed': '麦克风权限被拒绝：请在浏览器地址栏允许麦克风后重试',
          'service-not-allowed': '浏览器禁用了语音识别服务',
          'no-speech': '没听到声音，再点一下试试',
          'network': '语音识别网络不可用（Chrome 识别需联网），可换 Edge 试试',
          'aborted': '已取消'
        };
        setStatus(map[ev.error] || ('识别出错：' + ev.error), true);
      };
      rec.onend = function () {
        resetBtn();
        var text = finalText.trim();
        finalText = '';
        if (!text) return;
        if (!fillInput(text)) {
          setStatus('识别成功，但没找到聊天输入框，请刷新页面重试', true);
          return;
        }
        if (autoEl.checked) {
          setTimeout(function () {
            if (clickSend()) setStatus('✅ 已发送：' + text, false);
            else setStatus('✅ 已填入输入框，按回车发送', false);
          }, 180);
        } else {
          setStatus('✅ 已填入聊天输入框，按回车发送', false);
        }
      };
      rec.start();
    } catch (e) {
      resetBtn();
      setStatus('启动语音识别失败：' + e, true);
    }
  });
})();
</script>
</body>
</html>
"""


def build_mic_html() -> str:
    """构建麦克风语音输入条 HTML（点击开始说话 → 识别文字填入聊天输入框）。"""
    return MIC_HTML
