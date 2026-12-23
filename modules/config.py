"""全局配置：路径常量与 Secrets / 环境变量读取。"""
from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
# 数据目录（SQLite 数据库），云端部署时可挂载持久化磁盘并通过 STORAGE_DIR 指定
STORAGE_DIR = Path(os.environ.get("STORAGE_DIR") or BASE_DIR / "storage")
DB_PATH = STORAGE_DIR / "app.db"
# 音乐目录：位于 static/ 下，配合 .streamlit/config.toml 的 enableStaticServing
MUSIC_DIR = Path(os.environ.get("MUSIC_DIR") or BASE_DIR / "static" / "music")
# 内置歌曲目录（随仓库分发，均为开放授权的正版人声歌曲）
BUILTIN_DIR = Path(os.environ.get("BUILTIN_DIR") or BASE_DIR / "static" / "builtin")
# Streamlit 静态资源访问前缀（实际 URL 为 /app/static/music/<文件名>）
STATIC_MUSIC_URL = "app/static/music"
STATIC_BUILTIN_URL = "app/static/builtin"

APP_TITLE = "WordMomo · AI 智能陪伴"
LOGO_PATH = BASE_DIR / "resources" / "img.png"

# 上传限制
MAX_AUDIO_MB = 40
MAX_LRC_KB = 512


def setting(key: str, default: str = "") -> str:
    """优先读取 st.secrets，其次系统环境变量。"""
    try:
        value = st.secrets.get(key)
    except Exception:
        value = None
    if value not in (None, ""):
        return str(value)
    env = os.environ.get(key, "")
    return env if env else default


def ai_config() -> dict:
    """OpenAI 兼容接口配置，优先 OPENAI / AI 前缀，兼容 DEEPSEEK_API_KEY。"""
    api_key = setting("AI_API_KEY") or setting("OPENAI_API_KEY") or setting("DEEPSEEK_API_KEY")
    base_url = setting("AI_BASE_URL") or setting("OPENAI_BASE_URL")
    if not base_url and setting("DEEPSEEK_API_KEY") and not (setting("AI_API_KEY") or setting("OPENAI_API_KEY")):
        base_url = "https://api.deepseek.com"
    model = setting("AI_MODEL")
    if not model:
        model = "deepseek-chat" if base_url and "deepseek" in base_url else "gpt-4o-mini"
    return {
        "api_key": api_key,
        "base_url": base_url or None,
        "model": model,
        "configured": bool(api_key),
    }


def smtp_config() -> dict:
    """SMTP 邮件发送配置（用于发送登录验证码）。"""
    host = setting("SMTP_HOST")
    user = setting("SMTP_USER")
    password = setting("SMTP_PASSWORD")
    try:
        port = int(setting("SMTP_PORT", "465"))
    except ValueError:
        port = 465
    use_ssl = setting("SMTP_SSL", "true").strip().lower() not in ("0", "false", "no", "off")
    return {
        "host": host,
        "port": port,
        "user": user,
        "password": password,
        "sender": setting("SMTP_FROM") or user,
        "use_ssl": use_ssl,
        "configured": bool(host and user and password),
    }
