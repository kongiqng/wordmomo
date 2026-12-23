"""AI 人声回复：用浏览器内置 Web Speech API（speechSynthesis）朗读 AI 的回复。"""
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


VOICE_TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"></head>
<body>
<script>
(function () {
  var TEXT = __VOICE_TEXT__;
  var NONCE = "__VOICE_NONCE__";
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
    utter.lang = "zh-CN";
    utter.rate = 1.02;
    utter.pitch = 1.05;
    function pickVoice() {
      var list = synth.getVoices() || [];
      var best = null, any = null;
      for (var i = 0; i < list.length; i++) {
        var v = list[i];
        var lang = String(v.lang || "");
        if (/^zh([-_]|$)/i.test(lang) || /^cmn/i.test(lang)) {
          if (!any) any = v;
          if (/xiaoxiao|xiaoyi|yunxi|xiaohan|yunyang|huihui|yaoyao|kangkang/i.test(v.name || "")) {
            best = v; break;
          }
        }
      }
      return best || any;
    }
    function speakNow() {
      var chosen = pickVoice();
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


def build_voice_html(text: str, nonce: str | int = "") -> str:
    """构建朗读组件 HTML；text 清洗后为空时返回空壳（占位以保持 iframe 稳定）。"""
    clean = clean_speech_text(text)
    payload = (
        json.dumps(clean, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    return VOICE_TEMPLATE.replace("__VOICE_TEXT__", payload).replace(
        "__VOICE_NONCE__", str(nonce or "")
    )
