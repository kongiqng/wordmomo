"""WordMomo · AI 智能陪伴 + 音乐歌词播放器（Streamlit 主程序）。

功能：
1. 邮箱验证码登录 / 退出（首次登录自动注册，用户数据存入 SQLite）
2. AI 智能陪伴聊天（OpenAI 兼容接口，流式输出，聊天记录按用户持久化）
3. 音乐播放器 + LRC 歌词同步模式（唱片动画、沉浸歌词、收藏、上传）
4. AI 根据聊天心情从曲库推荐歌曲

启动：streamlit run app.py
"""
from __future__ import annotations

from html import escape

import streamlit as st
from streamlit.components.v1 import html as legacy_html

from modules import ai, auth, db, music
from modules.config import APP_TITLE, LOGO_PATH, ai_config, smtp_config

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🎧",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": "https://www.qq.com",
        "Report a bug": "https://www.qq.com",
        "About": "# WordMomo · AI 智能陪伴\n验证码登录 · AI 陪伴聊天 · 音乐与同步歌词",
    },
)

GLOBAL_CSS = """
<style>
  .stApp {
    background:
      radial-gradient(1000px 520px at 88% -10%, rgba(139,92,246,.22), transparent 62%),
      radial-gradient(900px 480px at -8% 108%, rgba(236,72,153,.18), transparent 62%);
  }
  [data-testid="stSidebar"] { background: rgba(16,13,44,.62); }
  .welcome-card {
    border-radius: 20px; padding: 24px 26px; margin-bottom: 14px;
    background: linear-gradient(135deg, rgba(76,29,149,.55), rgba(30,27,75,.68));
    border: 1px solid rgba(255,255,255,.09);
  }
  .welcome-title { font-size: 20px; font-weight: 800; margin-bottom: 8px; }
  .welcome-sub { font-size: 14px; color: #cfc8f5; line-height: 1.9; }
  .login-title { font-size: 24px; font-weight: 800; margin-bottom: 6px; text-align: center; }
  .login-sub { font-size: 13px; color: #b9b3dc; margin-bottom: 10px; text-align: center; line-height: 1.7; }
  .login-footer { font-size: 12px; color: #9a94c2; text-align: center; margin-top: 10px; line-height: 1.7; }
</style>
"""


def inject_css() -> None:
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)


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

def render_sidebar(user: dict, settings: dict) -> None:
    display = user["nickname"] or user["email"].split("@")[0]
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

        with st.expander("🧹 对话管理", expanded=False):
            count = db.count_chat_messages(user["id"])
            st.caption(f"数据库中已保存 {count} 条你的聊天记录（按账号隔离）")
            if st.button("🗑 清空我的聊天记录", use_container_width=True, disabled=count == 0):
                db.clear_chat_messages(user["id"])
                st.rerun()

        st.divider()
        cfg = ai_config()
        st.caption(f"🤖 AI 引擎：{cfg['model']} · {'已配置' if cfg['configured'] else '未配置'}")
        if smtp_config()["configured"]:
            st.caption("📮 邮件服务：SMTP 已配置")
        else:
            st.caption("📮 邮件服务：演示模式（验证码显示在登录页）")


# ---------------------------------------------------------------------------
# AI 陪伴聊天
# ---------------------------------------------------------------------------

def render_chat(user: dict, settings: dict) -> None:
    uid = user["id"]
    display = user["nickname"] or user["email"].split("@")[0]
    companion = settings["companion_name"]

    st.markdown(f"#### 💬 和 {companion} 聊聊天")
    history = db.get_chat_messages(uid, limit=100)

    if not history:
        st.markdown(
            f"""<div class="welcome-card">
              <div class="welcome-title">👋 你好，{escape(display)}</div>
              <div class="welcome-sub">我是 <b>{escape(companion)}</b>，一个一直在线的 AI 陪伴伙伴。<br>
              可以和我说说今天的心情、烦恼或小确幸；<br>
              也可以点右侧的「🎧 AI 推歌」，让我根据你的心情放一首歌。</div>
            </div>""",
            unsafe_allow_html=True,
        )
    else:
        for msg in history:
            avatar = "🙂" if msg["role"] == "user" else "🌙"
            with st.chat_message(msg["role"], avatar=avatar):
                st.write(msg["content"])

    prompt = st.chat_input(f"和 {companion} 说点什么吧…")
    if not prompt:
        return

    with st.chat_message("user", avatar="🙂"):
        st.write(prompt)
    db.add_chat_message(uid, "user", prompt)

    with st.chat_message("assistant", avatar="🌙"):
        if not ai.is_configured():
            reply = "（管理员还没有配置 AI 接口：请在 Secrets / 环境变量中设置 AI_API_KEY、OPENAI_API_KEY 或 DEEPSEEK_API_KEY 后重启）"
            st.write(reply)
        else:
            try:
                reply = st.write_stream(
                    ai.stream_reply(history + [{"role": "user", "content": prompt}], settings, display)
                )
                if not isinstance(reply, str):
                    reply = "".join(str(x) for x in reply) if reply else ""
            except Exception as exc:  # noqa: BLE001 - 向用户展示友好错误
                reply = f"抱歉，AI 服务暂时开小差了：{exc}"
                st.error(reply)
    db.add_chat_message(uid, "assistant", reply)


# ---------------------------------------------------------------------------
# 音乐馆：播放器 + 歌词模式 + 曲库操作
# ---------------------------------------------------------------------------

def render_music(user: dict) -> None:
    uid = user["id"]
    songs = db.list_songs()

    st.markdown("#### 🎵 音乐馆 · 歌词模式")
    if not songs:
        st.info("曲库还是空的，在下方上传一首音乐吧 🎵")
        return

    song_map = {s["id"]: s for s in songs}
    fav_ids = db.get_favorite_ids(uid)

    if st.session_state.get("current_song_id") not in song_map:
        st.session_state["current_song_id"] = songs[0]["id"]
    current = song_map[st.session_state["current_song_id"]]
    current_index = next(i for i, s in enumerate(songs) if s["id"] == current["id"])

    if st.session_state.get("rec_reason"):
        st.info(f"🎧 AI 推荐《{current['title']}》：{st.session_state['rec_reason']}")

    lrc_text = music.read_lrc(current.get("lrc_filename"))
    if music.has_timed_lyrics(lrc_text):
        sync_tag = "同步歌词"
    elif lrc_text:
        sync_tag = "普通歌词"
    else:
        sync_tag = "暂无歌词"
    st.caption(
        f"正在播放：{current['title']} — {current['artist']} · {sync_tag} · 已播放 {current['play_count']} 次"
    )

    # 自定义 HTML 播放器（唱片动画 + LRC 同步歌词 + 沉浸歌词模式）
    player_html = music.build_player_html(current, lrc_text)
    if hasattr(st, "iframe"):  # Streamlit 1.69+ 新 API
        st.iframe(player_html, height=468)
    else:  # 兼容旧版本
        legacy_html(player_html, height=468, scrolling=False)

    picker_key = f"song_picker_{current['id']}"

    def _on_pick() -> None:
        picked = st.session_state.get(picker_key)
        if picked and picked != current["id"]:
            st.session_state["current_song_id"] = picked
            st.session_state.pop("rec_reason", None)
            db.increment_play(picked)

    st.selectbox(
        "选择歌曲",
        options=[s["id"] for s in songs],
        index=current_index,
        format_func=lambda sid: (
            ("❤ " if sid in fav_ids else "")
            + song_map[sid]["title"]
            + f" — {song_map[sid]['artist']}"
            + ("  ▶ 正在播放" if sid == current["id"] else "")
        ),
        key=picker_key,
        on_change=_on_pick,
        label_visibility="collapsed",
    )

    c1, c2, c3, c4 = st.columns(4)
    if c1.button("⏮ 上一首", use_container_width=True):
        target = songs[(current_index - 1) % len(songs)]
        st.session_state["current_song_id"] = target["id"]
        st.session_state.pop("rec_reason", None)
        db.increment_play(target["id"])
        st.rerun()
    fav_label = "💔 取消收藏" if current["id"] in fav_ids else "❤ 收藏"
    if c2.button(fav_label, use_container_width=True):
        db.toggle_favorite(uid, current["id"])
        st.rerun()
    if c3.button("下一首 ⏭", use_container_width=True):
        target = songs[(current_index + 1) % len(songs)]
        st.session_state["current_song_id"] = target["id"]
        st.session_state.pop("rec_reason", None)
        db.increment_play(target["id"])
        st.rerun()
    if c4.button("🎧 AI 推歌", use_container_width=True):
        if not ai.is_configured():
            st.warning("AI 接口未配置，暂时无法根据心情推歌。")
        else:
            with st.spinner("AI 正在根据你的心情挑歌…"):
                try:
                    rec = ai.recommend_song(db.get_chat_messages(uid, limit=12), songs)
                except Exception as exc:  # noqa: BLE001
                    rec = None
                    st.error(f"AI 推歌失败：{exc}")
            if rec:
                st.session_state["current_song_id"] = rec["song"]["id"]
                st.session_state["rec_reason"] = rec["reason"]
                db.increment_play(rec["song"]["id"])
                st.rerun()
            elif ai.is_configured():
                st.error("AI 推歌失败，请稍后再试。")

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

    my_songs = [s for s in songs if s.get("uploaded_by") == uid]
    if my_songs:
        with st.expander(f"🗂 管理我上传的歌曲（{len(my_songs)}）", expanded=False):
            for s in my_songs:
                cols = st.columns([4, 1])
                lrc_mark = " 🎼" if s.get("lrc_filename") else ""
                cols[0].markdown(f"**{s['title']}**{lrc_mark} — {s['artist']}")
                if cols[1].button("删除", key=f"del_song_{s['id']}"):
                    deleted = db.delete_song(s["id"])
                    if deleted:
                        music.remove_song_files(deleted)
                    if st.session_state.get("current_song_id") == s["id"]:
                        st.session_state.pop("current_song_id", None)
                    st.rerun()


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def main() -> None:
    db.init_db()
    music.ensure_builtin_song()
    inject_css()
    if LOGO_PATH.is_file():
        st.logo(str(LOGO_PATH))

    user = auth.current_user()
    if not user:
        render_login()
        return

    settings = db.get_settings(user["id"])
    render_sidebar(user, settings)

    left, right = st.columns([1.1, 1], gap="large")
    with left:
        render_chat(user, settings)
    with right:
        render_music(user)


main()
