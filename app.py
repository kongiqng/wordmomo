"""WordMomo · AI 智能陪伴 + 情景电台音乐播放器（Streamlit 主程序）。

功能：
1. 邮箱验证码登录 / 退出（首次登录自动注册，用户数据存入 SQLite）
2. 🎬 情景电台：6 个情景一键切换，联动播放对应情绪歌曲与 AI 聊天语气
3. AI 智能陪伴聊天（OpenAI 兼容接口，流式输出，聊天记录按用户持久化）
4. 一体化歌单播放器：播放/暂停/切歌/随机/循环/睡眠定时/沉浸歌词/主题色随歌切换
5. 曲库管理：AI 推歌、随机播放、收藏、上传（音频 + LRC 自动配对）、删除自己上传的歌曲
6. 内置 7 首歌手演唱的开放授权歌曲（CC BY / CC BY-SA / CC0），应用内展示版权署名
7. 在线搜歌：从 Wikimedia Commons 开放授权曲库搜索并直接试听，支持 AI 按心情找歌

启动：streamlit run app.py
"""
from __future__ import annotations

import base64
import random
import time
from html import escape
from urllib.parse import quote

import streamlit as st
from streamlit.components.v1 import html as legacy_html

from modules import ai, auth, db, music, speech, voice, websearch
from modules import config as _config_mod
from modules import player_template as _player_template_mod
from modules.config import APP_TITLE, LOGO_PATH, ai_config, smtp_config

# Streamlit Cloud 在仓库更新后可能只重跑 app.py 而不重启进程，
# 导致 sys.modules 中残留旧版模块（例如缺少新函数而报 AttributeError）。
# 检测到模块版本不匹配时原地 reload，自愈而不需要手动重启应用。
if (
    not hasattr(music, "ensure_builtin_songs")
    or not hasattr(db, "update_song_meta")
    or not hasattr(db, "update_voice_reply")
    or not hasattr(db, "update_voice_pref")
    or not hasattr(db, "update_voice_clone")
    or not hasattr(ai, "suggest_search_query")
    or not hasattr(_config_mod, "BUILTIN_DIR")
    or not hasattr(voice, "build_mic_html")
    or not hasattr(voice, "build_audio_reply_html")
    or not hasattr(speech, "clone_voice")
    or "listDrawer" not in getattr(_player_template_mod, "PLAYER_TEMPLATE", "")
):
    import importlib

    for _name in ("config", "db", "ai", "player_template", "music", "websearch", "voice", "speech"):
        importlib.reload(importlib.import_module(f"modules.{_name}"))

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🎧",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": "https://www.qq.com",
        "Report a bug": "https://www.qq.com",
        "About": "# WordMomo · AI 智能陪伴\n验证码登录 · 情景电台 · AI 陪伴聊天 · 歌单与歌词",
    },
)

# ---------------------------------------------------------------------------
# 情景电台配置
# ---------------------------------------------------------------------------

SCENES: dict[str, dict] = {
    "night": {
        "emoji": "🌙",
        "label": "深夜电台",
        "mood": "night",
        "accent": "#8b5cf6",
        "subtitle": "夜色正好，陪你聊聊今天",
        "greeting": "夜深了，今天过得怎么样？不管开心还是难熬，我都在这里听你说。",
        "prompt": "现在是深夜电台时间。请用温柔、略带夜晚静谧感的语气回应，像深夜电台主播一样轻声陪伴，"
        "可以引用夜色、星光、晚风等意象，但不要说教。",
        "quick": [
            ("聊聊今天", "想和你聊聊今天发生的事"),
            ("有点睡不着", "有点睡不着，陪我聊一会儿吧"),
            ("安排明天", "帮我梳理一下明天的安排"),
            ("说句晚安", "对我说一句晚安吧"),
        ],
    },
    "focus": {
        "emoji": "📚",
        "label": "专注自习",
        "mood": "focus",
        "accent": "#3b82f6",
        "subtitle": "进入心流，一段一段完成",
        "greeting": "进入专注模式啦！先定一个小目标，我陪你一段一段完成，累了就按空格键歇口气。",
        "prompt": "现在是专注自习陪伴时间。请用简洁、清晰、鼓励性的语气回应，帮助用户拆分任务、减少拖延、"
        "保持专注，回复尽量短小精悍，像靠谱的学习搭子一样。",
        "quick": [
            ("定个计划", "帮我定一个 25 分钟的专注计划"),
            ("总分心", "我学习时总是分心，怎么办"),
            ("学不进去", "有点学不进去了，心里很烦"),
            ("考试紧张", "快要考试了，好紧张"),
        ],
    },
    "morning": {
        "emoji": "☀️",
        "label": "清晨唤醒",
        "mood": "morning",
        "accent": "#22d3ee",
        "subtitle": "用一首歌和一句问候开启新一天",
        "greeting": "早安呀！新的一天从一首歌开始，先喝口水伸个懒腰，告诉我今天最期待的一件事吧。",
        "prompt": "现在是清晨唤醒时间。请用清爽、有朝气的语气回应，帮用户元气满满地开启新一天，"
        "可以提醒喝水、伸懒腰、列今日三件小事。",
        "quick": [
            ("早安鼓励", "早安！给我一句元气满满的鼓励"),
            ("今日三件事", "帮我列一列今天最重要的三件事"),
            ("没睡好", "昨晚没睡好，现在有点困"),
            ("先做什么", "今天事情好多，我该先做什么"),
        ],
    },
    "healing": {
        "emoji": "💗",
        "label": "治愈时刻",
        "mood": "healing",
        "accent": "#ec4899",
        "subtitle": "把情绪放轻，让音乐先抱抱你",
        "greeting": "辛苦了，先深呼吸三次。把今天压在心里的事说给我听吧，不想说也没关系，我们安静听歌。",
        "prompt": "现在是治愈时刻。请用格外温柔、有耐心、共情的语气回应，先接住情绪再给轻量的建议，"
        "不要说大道理，可以适当用比喻和温暖的小意象，像轻轻抱住对方一样说话。",
        "quick": [
            ("有点难过", "今天有点难过，想被安慰一下"),
            ("抱抱我", "抱抱我吧"),
            ("治愈的话", "说几句治愈我的话吧"),
            ("夸夸我", "夸夸今天的我吧"),
        ],
    },
    "energy": {
        "emoji": "⚡",
        "label": "活力充电",
        "mood": "energy",
        "accent": "#f59e0b",
        "subtitle": "电量不足？来首歌回回血",
        "greeting": "充电时间到！⚡ 把肩膀抖一抖，跟着音乐动起来，告诉我你正在为哪件事冲刺？",
        "prompt": "现在是活力充电时间。请用热情、元气、带点俏皮打气的语气回应，像啦啦队一样为用户加油，"
        "可以给出口号式短句和可立即执行的小行动。",
        "quick": [
            ("打打气", "给我打打气吧，我快没劲了"),
            ("想偷懒", "今天好想偷懒啊"),
            ("喊个口号", "帮我喊一句专属口号"),
            ("开心小事", "推荐一件能马上做的开心小事"),
        ],
    },
    "sleep": {
        "emoji": "💤",
        "label": "睡前哄睡",
        "mood": "sleep",
        "accent": "#a78bfa",
        "subtitle": "调低音量，慢慢进入梦乡",
        "greeting": "把灯调暗，把声音放轻。跟我一起慢慢呼吸，想到什么就说什么，说着说着就睡着啦。",
        "prompt": "现在是睡前哄睡时间。请用轻柔、缓慢、安抚性的语气回应，句子要短，节奏要慢，"
        "可以引导深呼吸、想象放松场景或讲一段温柔的睡前小故事，不要提出需要动脑的问题。",
        "quick": [
            ("睡不着", "我睡不着，帮我放松一下"),
            ("哄哄我", "随便聊聊哄哄我吧"),
            ("有点焦虑", "今天有点焦虑，静不下来"),
            ("晚安故事", "给我讲个晚安小故事"),
        ],
    },
}

DEFAULT_SCENE = "night"

MOOD_EMOJI = {
    "night": "🌙",
    "focus": "📚",
    "morning": "☀️",
    "sleep": "💤",
    "healing": "💗",
    "energy": "⚡",
    "fun": "🎈",
    "upload": "🎤",
    "online": "🌐",
    "chill": "✨",
}

# AI 找不到关键词时的兑底搜索词（按情景）
SCENE_SEARCH_FALLBACK = {
    "night": "ambient night",
    "focus": "study piano",
    "morning": "morning acoustic",
    "healing": "healing piano",
    "energy": "upbeat pop",
    "sleep": "lullaby",
}

# ---------------------------------------------------------------------------
# 全局样式
# ---------------------------------------------------------------------------

GLOBAL_CSS = """
<style>
  .stApp {
    background:
      radial-gradient(900px 480px at 85% -5%, rgba(139,92,246,.30), transparent 62%),
      radial-gradient(760px 440px at -5% 105%, rgba(236,72,153,.22), transparent 62%),
      radial-gradient(560px 360px at 50% 115%, rgba(34,211,238,.10), transparent 65%),
      linear-gradient(160deg, #0f0c29 0%, #151040 38%, #1c1450 62%, #120d34 100%);
    background-size: 160% 160%, 160% 160%, 160% 160%, 100% 100%;
    animation: bgDrift 24s ease-in-out infinite alternate;
  }
  @keyframes bgDrift {
    from { background-position: 0% 0%, 100% 100%, 50% 100%, 0 0; }
    to { background-position: 30% 22%, 70% 78%, 40% 80%, 0 0; }
  }
  [data-testid="stSidebar"] {
    background: rgba(16,13,44,.66);
    border-right: 1px solid rgba(255,255,255,.06);
  }
  .stButton > button {
    border-radius: 12px;
    transition: transform .15s ease, box-shadow .2s ease, border-color .2s ease;
  }
  .stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 18px rgba(0,0,0,.28);
  }
  .stButton > button[kind="secondary"]:hover { border-color: rgba(139,92,246,.6); }
  .st-key-scene_pills button {
    border-radius: 999px;
    transition: transform .15s ease, box-shadow .2s ease;
  }
  .st-key-scene_pills button:hover { transform: translateY(-1px); }
  [data-testid="stChatMessage"] {
    border-radius: 16px;
    padding: 10px 14px;
    margin-bottom: 8px;
    background: rgba(255,255,255,.035);
    border: 1px solid rgba(255,255,255,.06);
    animation: fadeUp .3s ease;
  }
  @keyframes fadeUp {
    from { opacity: 0; transform: translateY(6px); }
    to { opacity: 1; transform: none; }
  }
  [data-testid="stExpander"] details {
    border-radius: 16px;
    background: rgba(255,255,255,.03);
    border: 1px solid rgba(255,255,255,.08);
  }
  .welcome-card {
    position: relative;
    border-radius: 20px; padding: 22px 24px; margin-bottom: 14px; overflow: hidden;
    background: linear-gradient(135deg, rgba(76,29,149,.55), rgba(30,27,75,.68));
    border: 1px solid rgba(255,255,255,.09);
    animation: fadeUp .4s ease;
  }
  .welcome-card::after {
    content: ""; position: absolute; width: 180px; height: 180px; border-radius: 50%;
    right: -60px; top: -70px; pointer-events: none;
    background: radial-gradient(circle, rgba(236,72,153,.35), transparent 70%);
  }
  .welcome-title { font-size: 20px; font-weight: 800; margin-bottom: 6px; }
  .welcome-sub { font-size: 14px; color: #cfc8f5; line-height: 1.9; }
  .scene-banner {
    position: relative; display: flex; gap: 12px; align-items: center;
    padding: 14px 16px; margin-bottom: 12px; border-radius: 18px; overflow: hidden;
    background: linear-gradient(135deg, rgba(255,255,255,.09), rgba(255,255,255,.03));
    border: 1px solid rgba(255,255,255,.10);
    border-left: 3px solid var(--scene-accent);
  }
  .scene-banner::after {
    content: ""; position: absolute; inset: 0; pointer-events: none;
    background: linear-gradient(110deg, transparent 30%, rgba(255,255,255,.08) 45%, transparent 60%);
    transform: translateX(-100%);
    animation: shimmer 5.5s ease-in-out infinite;
  }
  @keyframes shimmer {
    0%, 55% { transform: translateX(-100%); }
    100% { transform: translateX(100%); }
  }
  .scene-emoji {
    flex: 0 0 44px; width: 44px; height: 44px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center; font-size: 22px;
    background: var(--scene-soft);
    box-shadow: 0 0 18px var(--scene-glow);
  }
  .scene-name { font-size: 14px; font-weight: 800; color: #fff; }
  .scene-sub { font-size: 11px; font-weight: 500; color: #b9b3dc; margin-left: 6px; }
  .scene-greet { font-size: 13px; color: #d7d1f7; line-height: 1.65; margin-top: 3px; }
  .rec-card {
    padding: 10px 14px; border-radius: 14px; margin-bottom: 8px; font-size: 13px; color: #efeaff;
    background: linear-gradient(90deg, rgba(139,92,246,.24), rgba(236,72,153,.16));
    border: 1px solid rgba(255,255,255,.10);
    animation: fadeUp .35s ease;
  }
  .song-meta { font-size: 12px; color: #9a94c2; }
  .song-meta a { color: #c4b5fd; text-decoration: none; }
  .song-meta a:hover { text-decoration: underline; }
  .login-title {
    font-size: 26px; font-weight: 800; margin-bottom: 6px; text-align: center;
    background: linear-gradient(90deg, #c4b5fd, #f0abfc, #67e8f9, #c4b5fd);
    background-size: 200% auto;
    -webkit-background-clip: text; background-clip: text; color: transparent;
    animation: gradientMove 5s linear infinite;
  }
  @keyframes gradientMove { to { background-position: 200% center; } }
  .login-sub { font-size: 13px; color: #b9b3dc; margin-bottom: 10px; text-align: center; line-height: 1.7; }
  .login-footer { font-size: 12px; color: #9a94c2; text-align: center; margin-top: 10px; line-height: 1.7; }
</style>
"""


def inject_css() -> None:
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)


def _hex_rgba(hex_color: str, alpha: float) -> str:
    h = str(hex_color or "#8b5cf6").lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except (ValueError, IndexError):
        r, g, b = 139, 92, 246
    return f"rgba({r},{g},{b},{alpha})"


def scene_banner_html(scene: dict) -> str:
    accent = scene["accent"]
    style = (
        f"--scene-accent:{accent};"
        f"--scene-soft:{_hex_rgba(accent, 0.28)};"
        f"--scene-glow:{_hex_rgba(accent, 0.5)};"
    )
    return (
        f'<div class="scene-banner" style="{style}">'
        f'<div class="scene-emoji">{scene["emoji"]}</div>'
        '<div class="scene-body">'
        f'<div class="scene-name">{escape(scene["label"])}'
        f'<span class="scene-sub">{escape(scene["subtitle"])}</span></div>'
        f'<div class="scene-greet">{escape(scene["greeting"])}</div>'
        "</div></div>"
    )


def request_play(song_id: int) -> None:
    """请求播放器载入并播放指定歌曲（nonce 保证 iframe 重新载入）。"""
    st.session_state["player_req"] = {
        "id": song_id,
        "autoplay": True,
        "nonce": time.time_ns(),
    }


def current_songs() -> list[dict]:
    return db.list_songs()


# ---------------------------------------------------------------------------
# 登录页
# ---------------------------------------------------------------------------

def render_login() -> None:
    _, mid, _ = st.columns([1, 1.15, 1])
    with mid:
        with st.container(border=True):
            if LOGO_PATH.is_file():
                st.image(str(LOGO_PATH), width=84)
            st.markdown('<div class="login-title">🎧 WordMomo · AI 智能陪伴</div>', unsafe_allow_html=True)
            st.markdown(
                '<div class="login-sub">验证码登录 · 首次登录自动注册<br>'
                "情景电台 · 歌单播放器 · AI 陪伴聊天<br>"
                "聊天记录、人设设置与收藏都会保存在你的账号下</div>",
                unsafe_allow_html=True,
            )

            email = st.text_input("邮箱", placeholder="you@example.com", key="login_email")
            nickname = st.text_input("昵称（选填）", placeholder="想让 AI 怎么称呼你？", key="login_nickname")

            if st.button("📮 发送验证码", use_container_width=True):
                res = auth.request_login_code(email)
                if res["ok"]:
                    st.session_state["login_sent_email"] = email.strip().lower()
                    st.session_state["login_notice"] = res["message"]
                    st.session_state["login_demo_code"] = res.get("demo_code")
                    st.session_state.pop("login_error", None)
                    if res.get("demo_code"):
                        # 演示模式：自动把验证码填入下方输入框
                        st.session_state["login_code"] = res["demo_code"]
                else:
                    st.session_state["login_error"] = res["message"]

            if st.session_state.get("login_error"):
                st.error(st.session_state["login_error"])
            if st.session_state.get("login_notice"):
                st.info(st.session_state["login_notice"])
            demo_code = st.session_state.get("login_demo_code")
            if demo_code:
                st.warning(f"🔑 演示模式验证码：**{demo_code}**（已自动填入下方，配置 SMTP 后改为邮箱发送）")

            code = st.text_input(
                "验证码", max_chars=6, placeholder="6 位数字", key="login_code"
            )
            if st.button("🔓 登录 / 注册", type="primary", use_container_width=True):
                sent_email = st.session_state.get("login_sent_email") or email
                res = auth.verify_login_code(sent_email, code, nickname=nickname)
                if res["ok"]:
                    auth.login_session(res["user"])
                    st.rerun()
                else:
                    st.error(res["message"])

            st.markdown(
                '<div class="login-footer">验证码 5 分钟内有效 · 60 秒内不可重复发送<br>'
                "未配置 SMTP 时自动进入演示模式直接显示验证码</div>",
                unsafe_allow_html=True,
            )


# ---------------------------------------------------------------------------
# 侧边栏
# ---------------------------------------------------------------------------

def render_sidebar(user: dict, settings: dict, scene_key: str) -> None:
    display = user["nickname"] or user["email"].split("@")[0]
    scene = SCENES[scene_key]
    with st.sidebar:
        st.markdown(f"### 👋 你好，{escape(display)}")
        st.caption(f"📧 {user['email']}")
        if st.button("🚪 退出登录", use_container_width=True):
            auth.logout()
            st.rerun()
        st.divider()

        with st.expander("⚙️ 陪伴人设设置", expanded=False):
            name = st.text_input("陪伴者名字", value=settings["companion_name"], key="set_name")
            trait = st.text_area("性格特征", value=settings["companion_trait"], height=110, key="set_trait")
            style = st.text_area("回复风格", value=settings["reply_style"], height=84, key="set_style")
            if st.button("💾 保存设置", type="primary", use_container_width=True):
                db.update_settings(user["id"], name, trait, style)
                st.toast("陪伴设置已保存")
                st.rerun()

        voice_on = st.toggle(
            "🔊 AI 人声回复",
            value=bool(settings.get("voice_reply", 0)),
            key="voice_toggle",
            help="开启后，AI 的每条新回复会自动用语音朗读出来（使用浏览器内置语音）；关闭则只显示文字",
        )
        if bool(settings.get("voice_reply", 0)) != bool(voice_on):
            db.update_voice_reply(user["id"], voice_on)
            st.toast("🔊 已开启 AI 人声回复" if voice_on else "🔇 已关闭 AI 人声回复")

        if voice_on:
            db_voice = settings.get("voice_name") or "auto"
            try:
                db_rate = float(settings.get("voice_rate") or 1.0)
            except (TypeError, ValueError):
                db_rate = 1.0
            db_rate = min(1.5, max(0.7, db_rate))
            # 创建 / 删除「我的音色」后由程序指定下一轮选中的音色（在控件创建前写入 session_state）
            pending_voice = st.session_state.pop("pending_voice_select", None)
            if pending_voice in voice.VOICE_OPTIONS:
                init_voice = pending_voice
            else:
                init_voice = st.session_state.get("voice_name") or db_voice
            st.session_state["voice_name"] = voice.normalize_voice_key(init_voice)
            try:
                init_rate = float(st.session_state.get("voice_rate") or db_rate)
            except (TypeError, ValueError):
                init_rate = db_rate
            st.session_state["voice_rate"] = min(1.5, max(0.7, init_rate))

            voice_keys = list(voice.VOICE_OPTIONS.keys())
            picked_voice = st.selectbox(
                "🗣 声音偏好",
                options=voice_keys,
                format_func=lambda k: voice.VOICE_OPTIONS[k],
                key="voice_name",
                help="浏览器内置音色免费；「我的音色」用你录音克隆的声音朗读 AI 回复（需先在下方创建）",
            )
            picked_rate = st.slider(
                "⏩ 语速",
                min_value=0.7,
                max_value=1.5,
                step=0.1,
                key="voice_rate",
            )
            clone_uri = (settings.get("voice_clone_uri") or "").strip()
            if picked_voice == "cloned" and not clone_uri:
                st.caption(
                    "⚠️ 还没有创建「我的音色」：在下方录音创建；未创建前会先用默认中文语音朗读"
                )
            if picked_voice != db_voice or abs(float(picked_rate) - db_rate) > 1e-6:
                db.update_voice_pref(user["id"], picked_voice, picked_rate)

            with st.expander("🎙 我的音色 · 录音克隆", expanded=not clone_uri):
                st.caption(
                    "录一段 8~10 秒（不超过 30 秒）清晰、背景安静的声音，照着朗读稿念，"
                    "即可复刻「你的音色」让 AI 用这个声音说话（硅基流动 CosyVoice2，按量计费）"
                )
                if clone_uri:
                    st.success(f"🎙 当前音色：{settings.get('voice_clone_name') or '我的音色'}")
                st.text_input(
                    "🔑 硅基流动 API Key（已在 Secrets / 环境变量配置可留空）",
                    type="password",
                    key="sf_api_key",
                    placeholder="pk-... 或 sk-...",
                    help="仅保存在当前浏览器会话中，不写入数据库或磁盘；长期使用请配置 SILICONFLOW_API_KEY",
                )
                st.markdown(f"**📖 朗读稿**：{speech.CLONE_READ_TEXT}")
                rec = st.audio_input("🎤 点击麦克风录制（照着朗读稿念）", key="clone_rec")
                if st.button(
                    "✨ 创建我的音色",
                    type="primary",
                    use_container_width=True,
                    disabled=not (rec is not None and speech.is_configured()),
                ):
                    with st.spinner("正在上传录音并复刻音色（约 5~15 秒）…"):
                        res = speech.clone_voice(
                            rec.getvalue(),
                            getattr(rec, "name", "") or "voice.wav",
                            speech.CLONE_READ_TEXT,
                            custom_name=f"wm{user['id']}{int(time.time()) % 100000}",
                        )
                    if res["ok"]:
                        db.update_voice_clone(user["id"], res["uri"], "我的音色")
                        db.update_voice_pref(user["id"], "cloned", db_rate)
                        st.session_state["pending_voice_select"] = "cloned"
                        st.toast("🎙 我的音色已创建，AI 会用你的音色说话了")
                        st.rerun()
                    else:
                        st.error(res["message"])
                if clone_uri and st.button("🗑 删除我的音色", use_container_width=True):
                    speech.delete_voice(clone_uri)
                    db.update_voice_clone(user["id"], "", "")
                    if db_voice == "cloned":
                        db.update_voice_pref(user["id"], "auto", db_rate)
                    st.session_state["pending_voice_select"] = "auto"
                    st.toast("🗑 已删除我的音色")
                    st.rerun()

        with st.expander("🧹 对话管理", expanded=False):
            count = db.count_chat_messages(user["id"])
            st.caption(f"数据库中已保存 {count} 条你的聊天记录（按账号隔离）")
            if st.button("🗑 清空我的聊天记录", use_container_width=True, disabled=count == 0):
                db.clear_chat_messages(user["id"])
                st.rerun()

        st.divider()
        st.caption(f"🎬 当前情景：{scene['emoji']} {scene['label']}")
        st.caption(f"🎵 曲库：{len(current_songs())} 首（内置 7 首开放授权人声歌曲）")
        cfg = ai_config()
        st.caption(f"🤖 AI 引擎：{cfg['model']} · {'已配置' if cfg['configured'] else '未配置'}")
        if smtp_config()["configured"]:
            st.caption("📮 邮件服务：SMTP 已配置")
        else:
            st.caption("📮 邮件服务：演示模式（验证码显示在登录页）")


# ---------------------------------------------------------------------------
# 情景电台
# ---------------------------------------------------------------------------

def render_scene_radio(user: dict, songs: list[dict]) -> str:
    """渲染情景选择 pills，并在切换时联动播放器与 AI 语气。返回当前情景 key。"""
    uid = user["id"]
    pending = st.session_state.pop("pending_scene", None)
    if pending in SCENES:
        # 在控件创建之前写入，程序化切换情景（如 AI 推歌后同步情景）
        st.session_state["scene_pills"] = pending

    stored = st.session_state.get("scene")
    pills_kwargs: dict = {}
    if "scene_pills" not in st.session_state:
        pills_kwargs["default"] = stored or DEFAULT_SCENE
    picked = st.pills(
        "情景电台",
        options=list(SCENES.keys()),
        format_func=lambda k: f"{SCENES[k]['emoji']} {SCENES[k]['label']}",
        key="scene_pills",
        required=True,
        label_visibility="collapsed",
        **pills_kwargs,
    ) or DEFAULT_SCENE

    if picked != stored:
        scene = SCENES[picked]
        from_pending = pending in SCENES
        st.session_state["scene"] = picked
        target = next(
            (s for s in songs if s.get("is_builtin") and s.get("mood") == scene["mood"]),
            None,
        )
        if from_pending:
            # 由 AI 推歌触发：播放器已由推歌逻辑切歌；仅当情景曲目不同时补一次联动
            cur_id = (st.session_state.get("player_req") or {}).get("id")
            if target and cur_id != target["id"]:
                request_play(target["id"])
                db.increment_play(target["id"])
            st.toast(f"{scene['emoji']} 已进入「{scene['label']}」")
        else:
            st.session_state.pop("rec_reason", None)
            if target:
                request_play(target["id"])
                db.increment_play(target["id"])
                if stored is not None:
                    st.toast(f"{scene['emoji']} 已进入「{scene['label']}」，正在播放《{target['title']}》")
    return picked


# ---------------------------------------------------------------------------
# AI 陪伴聊天
# ---------------------------------------------------------------------------

def _voice_enabled(settings: dict) -> bool:
    """当前会话是否开启 AI 人声回复（以界面开关为准，回退到数据库设置）。"""
    flag = st.session_state.get("voice_toggle")
    if flag is None:
        flag = settings.get("voice_reply", 0)
    return bool(flag)


def _current_voice_pref(settings: dict) -> tuple[str, float]:
    """当前会话的音色偏好与语速（界面控件优先，回退数据库设置）。"""
    vkey = st.session_state.get("voice_name") or settings.get("voice_name") or "auto"
    vkey = voice.normalize_voice_key(vkey)
    try:
        vrate = float(st.session_state.get("voice_rate") or settings.get("voice_rate") or 1.0)
    except (TypeError, ValueError):
        vrate = 1.0
    vrate = min(1.5, max(0.7, vrate))
    return vkey, vrate


def _render_voice_reply(settings: dict) -> None:
    """固定位置的语音回复组件：克隆音色 → 音频播放条；浏览器音色 → 1px 朗读 iframe。"""
    pending = st.session_state.get("tts_pending") or {}
    nonce = pending.get("nonce") or ""
    audio = pending.get("audio") or b""
    tts_err = st.session_state.pop("tts_error", None)
    if tts_err:
        st.toast(tts_err, icon="⚠️")
    if audio:
        b64 = base64.b64encode(audio).decode("ascii")
        html, height = voice.build_audio_reply_html(b64, nonce), 46
    else:
        vkey, vrate = _current_voice_pref(settings)
        if vkey == "cloned":
            vkey = "auto"  # 还没有克隆音频时回退到默认中文语音
        html = voice.build_voice_html(
            pending.get("text") or "",
            nonce,
            voice_key=vkey,
            rate=vrate,
        )
        height = 1
    if hasattr(st, "iframe"):  # Streamlit 1.69+ 新 API
        st.iframe(html, height=height)
    else:  # 兼容旧版本
        legacy_html(html, height=height, scrolling=False)


def _stream_reply(uid: int, settings: dict, display: str, prompt: str, scene_prompt: str) -> None:
    with st.chat_message("user", avatar="🙂"):
        st.write(prompt)
    db.add_chat_message(uid, "user", prompt)

    with st.chat_message("assistant", avatar="🌙"):
        if not ai.is_configured():
            reply = "（管理员还没有配置 AI 接口：请在 Secrets / 环境变量中设置 AI_API_KEY、OPENAI_API_KEY 或 DEEPSEEK_API_KEY 后重启）"
            st.write(reply)
        else:
            try:
                history = db.get_chat_messages(uid, limit=20)
                reply = st.write_stream(
                    ai.stream_reply(history, settings, display, scene_prompt=scene_prompt)
                )
                if not isinstance(reply, str):
                    reply = "".join(str(x) for x in reply) if reply else ""
            except Exception as exc:  # noqa: BLE001 - 向用户展示友好错误
                reply = f"抱歉，AI 服务暂时开小差了：{exc}"
                st.error(reply)
    db.add_chat_message(uid, "assistant", reply)
    if reply and _voice_enabled(settings):
        # 交给 render_chat 底部的常驻语音组件去读，避免 rerun 打断语音
        pending: dict = {"text": reply, "nonce": str(time.time_ns())}
        vkey, vrate = _current_voice_pref(settings)
        if vkey == "cloned":
            uri = (settings.get("voice_clone_uri") or "").strip()
            clean = voice.clean_speech_text(reply)
            if uri and clean and speech.is_configured():
                try:
                    with st.spinner("正在用你的音色生成语音…"):
                        pending["audio"] = speech.synthesize(clean, uri, speed=vrate)
                except Exception as exc:  # noqa: BLE001 - 合成失败回退浏览器语音
                    st.session_state["tts_error"] = f"克隆音色合成失败，已改用浏览器语音：{exc}"
        st.session_state["tts_pending"] = pending


def render_chat(user: dict, settings: dict, scene_key: str) -> None:
    uid = user["id"]
    display = user["nickname"] or user["email"].split("@")[0]
    companion = settings["companion_name"]
    scene = SCENES[scene_key]

    st.markdown(f"#### 💬 和 {escape(companion)} 聊聊天")
    st.markdown(scene_banner_html(scene), unsafe_allow_html=True)

    history = db.get_chat_messages(uid, limit=100)
    if not history:
        st.markdown(
            f"""<div class="welcome-card">
              <div class="welcome-title">👋 你好，{escape(display)}</div>
              <div class="welcome-sub">我是 <b>{escape(companion)}</b>，一个一直在线的 AI 陪伴伙伴。<br>
              右边可以切换「情景电台」，让音乐和我的语气一起进入状态；<br>
              也可以点「🎧 AI 推歌」，让我根据你的心情从歌单里挑一首。</div>
            </div>""",
            unsafe_allow_html=True,
        )
    else:
        for msg in history:
            avatar = "🙂" if msg["role"] == "user" else "🌙"
            with st.chat_message(msg["role"], avatar=avatar):
                st.write(msg["content"])

    # 情景快捷话题（点击即发送）
    quick_cols = st.columns(len(scene["quick"]) or 1)
    for i, (label, text) in enumerate(scene["quick"]):
        if quick_cols[i % len(quick_cols)].button(
            label, key=f"quick_{scene_key}_{i}", use_container_width=True
        ):
            st.session_state["pending_prompt"] = text
            st.rerun()

    pending = st.session_state.pop("pending_prompt", None)

    # 🎤 语音输入：浏览器语音识别 → 识别结果自动填入下方聊天输入框
    mic_html = voice.build_mic_html()
    if hasattr(st, "iframe"):
        st.iframe(mic_html, height=54)
    else:
        legacy_html(mic_html, height=54, scrolling=False)

    typed = st.chat_input(f"和 {companion} 说点什么吧…")
    prompt = pending or typed
    if prompt:
        _stream_reply(uid, settings, display, prompt, scene["prompt"])
        if pending:
            # 让新消息出现在历史记录的正确位置
            st.rerun()
    _render_voice_reply(settings)


# ---------------------------------------------------------------------------
# 音乐馆：歌单播放器 + 曲库管理 + 版权署名
# ---------------------------------------------------------------------------

def play_web_track(track: dict) -> None:
    """把在线搜索结果作为临时曲目加入播放器并立即播放。"""
    st.session_state["web_track"] = track
    st.session_state["player_req"] = {
        "id": track["id"],
        "autoplay": True,
        "nonce": time.time_ns(),
    }
    st.session_state.pop("rec_reason", None)
    st.toast(f"🌐 在线播放《{track['title']}》")
    st.rerun()


def _web_search(keyword: str) -> None:
    kw = (keyword or "").strip()
    if not kw:
        st.session_state["web_error"] = "请先输入搜索关键词（英文效果更好）"
        st.session_state["web_results"] = []
        st.rerun()
        return
    with st.spinner("正在搜索开放授权曲库…"):
        try:
            results = websearch.search_audio(kw, limit=8)
            err: str | None = None
        except Exception as exc:  # noqa: BLE001
            results, err = [], f"在线搜索失败：{exc}"
    st.session_state["web_query"] = kw
    st.session_state["web_results"] = results
    if err:
        st.session_state["web_error"] = err
    elif not results:
        st.session_state["web_error"] = f"没有找到与「{kw}」相关的开放授权音频，换个英文关键词试试"
    else:
        st.session_state["web_error"] = None
    st.rerun()


def _web_ai_search(user: dict, scene_key: str) -> None:
    if not ai.is_configured():
        st.session_state["web_error"] = "AI 接口未配置，无法智能找歌；可直接输入关键词搜索"
        st.rerun()
        return
    with st.spinner("AI 正在为你想搜索关键词…"):
        try:
            query = ai.suggest_search_query(
                db.get_chat_messages(user["id"], limit=10), SCENES[scene_key]["label"]
            )
        except Exception:  # noqa: BLE001
            query = ""
    if not query:
        query = SCENE_SEARCH_FALLBACK.get(scene_key, "relaxing music")
    _web_search(query)


def _ai_recommend(user: dict, songs: list[dict]) -> None:
    if not ai.is_configured():
        st.warning("AI 接口未配置，暂时无法根据心情推歌。")
        return
    with st.spinner("AI 正在根据你的心情挑歌…"):
        try:
            rec = ai.recommend_song(db.get_chat_messages(user["id"], limit=12), songs)
        except Exception as exc:  # noqa: BLE001
            st.error(f"AI 推歌失败：{exc}")
            return
    if not rec:
        st.error("AI 推歌失败，请稍后再试。")
        return
    song = rec["song"]
    request_play(song["id"])
    st.session_state["rec_reason"] = f"AI 推荐《{song['title']}》— {rec['reason']}"
    db.increment_play(song["id"])
    scene_match = next(
        (k for k, v in SCENES.items() if v["mood"] == song.get("mood")),
        None,
    )
    if scene_match and scene_match != st.session_state.get("scene"):
        st.session_state["pending_scene"] = scene_match
    else:
        st.toast(f"🎧 已切到《{song['title']}》")
    st.rerun()


def render_music(user: dict, songs: list[dict], fav_ids: set[int], scene_key: str) -> None:
    uid = user["id"]
    st.markdown("#### 🎵 音乐馆 · 歌单播放器")
    if not songs:
        st.info("曲库还是空的，在下方上传一首音乐吧 🎵")
        return
    song_map = {s["id"]: s for s in songs}
    web_track = st.session_state.get("web_track")
    extra_tracks = [web_track] if web_track else None

    req = st.session_state.get("player_req") or {}
    valid_ids = set(song_map)
    if web_track:
        valid_ids.add(web_track["id"])
    if req.get("id") not in valid_ids:
        req = {"id": songs[0]["id"], "autoplay": False, "nonce": 0}
        st.session_state["player_req"] = req

    if st.session_state.get("rec_reason"):
        st.markdown(
            f'<div class="rec-card">🎧 {escape(st.session_state["rec_reason"])}</div>',
            unsafe_allow_html=True,
        )

    player_html = music.build_player_html(
        songs,
        start_id=req["id"],
        autoplay=bool(req.get("autoplay")),
        nonce=req.get("nonce", 0),
        extra_tracks=extra_tracks,
    )
    if hasattr(st, "iframe"):  # Streamlit 1.69+ 新 API
        st.iframe(player_html, height=560)
    else:  # 兼容旧版本
        legacy_html(player_html, height=560, scrolling=False)

    b1, b2 = st.columns(2)
    if b1.button("🎧 AI 推歌", key="btn_ai_rec", use_container_width=True, type="primary"):
        _ai_recommend(user, songs)
    if b2.button("🎲 随机来一首", key="btn_random", use_container_width=True):
        candidates = [s for s in songs if s["id"] != req["id"]] or songs
        pick = random.choice(candidates)
        request_play(pick["id"])
        st.session_state.pop("rec_reason", None)
        db.increment_play(pick["id"])
        st.toast(f"🎲 随机播放《{pick['title']}》")
        st.rerun()

    with st.expander("🌐 在线搜歌（开放授权曲库 · 直接播放）", expanded=False):
        st.caption(
            "从 Wikimedia Commons 检索 CC / 公有领域的歌曲、器乐与朗读，点 ▶ 就能在本播放器里直接听，"
            "无版权风险（不含华语流行版权歌）。"
        )
        q_cols = st.columns([3.2, 1.1, 1.3])
        keyword = q_cols[0].text_input(
            "搜索关键词",
            value=st.session_state.get("web_query", ""),
            placeholder="如 love / piano / jazz / folk",
            key="web_query_input",
            label_visibility="collapsed",
        )
        if q_cols[1].button("🔍 搜索", key="btn_web_search", use_container_width=True):
            _web_search(keyword)
        if q_cols[2].button("✨ AI 帮我找", key="btn_web_ai", use_container_width=True):
            _web_ai_search(user, scene_key)

        if st.session_state.get("web_error"):
            st.warning(st.session_state["web_error"])
        for r in st.session_state.get("web_results") or []:
            row = st.columns([1, 6], gap="small", vertical_alignment="center")
            if row[0].button(
                "▶", key=f"webtrack_{r['id']}", help="在线播放这首", use_container_width=True
            ):
                play_web_track(r)
            row[1].markdown(
                f"🌐 **{escape(r['title'])}** — {escape(r['artist'])}  \n"
                f"<span class='song-meta'>{escape(r['license'])} · "
                f"<a href='{r['source_url']}' target='_blank' rel='noopener'>来源页面</a></span>",
                unsafe_allow_html=True,
            )
        if st.session_state.get("web_query"):
            kw_q = quote(st.session_state["web_query"])
            st.markdown(
                "<span class='song-meta'>想听华语流行原版？去官方平台搜索："
                f"<a href='https://music.163.com/#/search/m/?s={kw_q}' target='_blank' rel='noopener'>网易云音乐</a> · "
                f"<a href='https://y.qq.com/n/ryqq/search?w={kw_q}&t=song' target='_blank' rel='noopener'>QQ 音乐</a></span>",
                unsafe_allow_html=True,
            )

    with st.expander("📤 上传音乐 / 歌词（LRC）", expanded=False):
        for level, text in st.session_state.get("upload_messages", []):
            {"success": st.success, "info": st.info, "error": st.error}[level](text)
        up_artist = st.text_input(
            "歌手（选填，应用于本次上传的音频）", key="upload_artist", placeholder="例如：周杰伦"
        )
        files = st.file_uploader(
            "支持 mp3 / wav / ogg / m4a / flac；.lrc 歌词与音频同名会自动配对",
            type=["mp3", "wav", "ogg", "m4a", "flac", "lrc", "txt"],
            accept_multiple_files=True,
            key="music_uploader",
        )
        if st.button("📥 保存到曲库", type="primary", use_container_width=True, disabled=not files):
            payload = [(f.name, f.getvalue()) for f in files]
            msgs = music.save_uploads(payload, uid, up_artist)
            st.session_state["upload_messages"] = msgs
            st.rerun()

    with st.expander(f"🗂 曲库管理（共 {len(songs)} 首）", expanded=False):
        st.caption("▶ 立即播放 · ❤ 收藏 · 🗑 删除（仅自己上传的歌曲）")
        for s in songs:
            c = st.columns([1, 5.6, 1, 1], gap="small", vertical_alignment="center")
            if c[0].button("▶", key=f"play_song_{s['id']}", help="播放这首", use_container_width=True):
                request_play(s["id"])
                st.session_state.pop("rec_reason", None)
                db.increment_play(s["id"])
                st.rerun()
            emoji = MOOD_EMOJI.get(s.get("mood") or "chill", "✨")
            tag = "内置" if s.get("is_builtin") else "上传"
            lrc_mark = " · 含歌词" if s.get("lrc_filename") else ""
            meta = f"{tag}{lrc_mark} · 播放 {s.get('play_count', 0)} 次"
            c[1].markdown(
                f"{emoji} **{escape(s['title'])}** — {escape(s['artist'])}  \n"
                f"<span class='song-meta'>{escape(meta)}</span>",
                unsafe_allow_html=True,
            )
            is_fav = s["id"] in fav_ids
            if c[2].button(
                "❤" if is_fav else "🤍",
                key=f"fav_song_{s['id']}",
                help="取消收藏" if is_fav else "收藏",
                use_container_width=True,
            ):
                db.toggle_favorite(uid, s["id"])
                st.rerun()
            can_delete = (not s.get("is_builtin")) and s.get("uploaded_by") == uid
            if c[3].button(
                "🗑",
                key=f"del_song_{s['id']}",
                help="删除（仅自己上传）",
                disabled=not can_delete,
                use_container_width=True,
            ):
                deleted = db.delete_song(s["id"])
                if deleted:
                    music.remove_song_files(deleted)
                if (st.session_state.get("player_req") or {}).get("id") == s["id"]:
                    st.session_state.pop("player_req", None)
                st.rerun()

    with st.expander("🎼 音乐版权与署名", expanded=False):
        st.caption(
            "内置歌曲均为歌手演唱的开放授权作品（CC BY / CC BY-SA / CC0），来自 Wikimedia Commons，"
            "可按许可免费试听与再分发；CC BY 系作品须保留以下署名。"
        )
        for t in music.BUILTIN_TRACKS:
            st.markdown(
                f"**{escape(t['title'])}** — {escape(t['artist'])}  \n"
                f"<span class='song-meta'>许可："
                f"<a href='{t['license_url']}' target='_blank' rel='noopener'>{escape(t['license'])}</a> · "
                f"<a href='{t['source_url']}' target='_blank' rel='noopener'>来源页面</a></span>",
                unsafe_allow_html=True,
            )
        st.caption(
            "CC BY：保留署名即可使用；CC BY-SA：改编作品需以相同许可分享；CC0：公有领域贡献，无使用限制。"
        )


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def main() -> None:
    db.init_db()
    music.ensure_builtin_songs()
    inject_css()
    if LOGO_PATH.is_file():
        st.logo(str(LOGO_PATH))

    user = auth.current_user()
    if not user:
        render_login()
        return

    settings = db.get_settings(user["id"])
    songs = current_songs()
    fav_ids = db.get_favorite_ids(user["id"])

    left, right = st.columns([1.08, 1], gap="large")
    with right:
        st.markdown("#### 🎬 情景电台")
        scene_key = render_scene_radio(user, songs)
        render_music(user, songs, fav_ids, scene_key)
    with left:
        render_chat(user, settings, scene_key)
    render_sidebar(user, settings, scene_key)


main()
