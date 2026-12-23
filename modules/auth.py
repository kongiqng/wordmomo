"""验证码登录 / 退出与会话管理。"""
from __future__ import annotations

import hashlib
import random
import re
import time

import streamlit as st

from . import db, mailer
from .config import smtp_config

CODE_TTL = 300        # 验证码有效期（秒）
RESEND_INTERVAL = 60  # 重发冷却（秒）
MAX_ATTEMPTS = 5      # 最多尝试次数
EMAIL_RE = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match((email or "").strip()))


def _hash_code(email: str, code: str) -> str:
    raw = f"{email.strip().lower()}:{code}:wordmomo-salt"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def request_login_code(email: str) -> dict:
    """生成并发送验证码。返回 {ok, message, demo_code, cooldown}。"""
    email = (email or "").strip().lower()
    if not is_valid_email(email):
        return {"ok": False, "message": "请输入正确的邮箱地址"}

    now = time.time()
    latest = db.get_latest_code(email)
    if latest and now - latest["created_at"] < RESEND_INTERVAL:
        wait = int(RESEND_INTERVAL - (now - latest["created_at"])) + 1
        return {"ok": False, "message": f"发送太频繁，请 {wait} 秒后再试", "cooldown": wait}

    code = f"{random.randint(0, 999999):06d}"
    db.create_login_code(email, _hash_code(email, code), now + CODE_TTL, now)

    sent, info = mailer.send_verification_email(email, code)
    if sent:
        return {"ok": True, "message": f"验证码已发送到 {email}，5 分钟内有效", "demo_code": None}

    # 未配置 SMTP 时使用演示模式：验证码直接显示在页面上，方便本地体验
    if not smtp_config()["configured"]:
        return {
            "ok": True,
            "message": "当前为演示模式（未配置 SMTP），验证码直接显示在下方",
            "demo_code": code,
        }
    # SMTP 已配置但发送失败
    return {
        "ok": False,
        "message": f"{info}。请检查 Secrets 中的 SMTP_USER / SMTP_PASSWORD（邮箱授权码）是否正确；"
        "若暂时不想配置邮箱，将 SMTP_ 开头的配置项注释或删除即可回到演示模式",
    }


def verify_login_code(email: str, code: str, nickname: str = "") -> dict:
    """校验验证码，成功则自动注册 / 登录。返回 {ok, user} 或 {ok: False, message}。"""
    email = (email or "").strip().lower()
    code = (code or "").strip()
    if not is_valid_email(email):
        return {"ok": False, "message": "请输入正确的邮箱地址"}
    if not re.fullmatch(r"\d{6}", code):
        return {"ok": False, "message": "请输入 6 位数字验证码"}

    row = db.get_latest_code(email)
    if not row:
        return {"ok": False, "message": "请先点击「发送验证码」"}
    if row["used"]:
        return {"ok": False, "message": "该验证码已使用，请重新获取"}
    if time.time() > row["expires_at"]:
        return {"ok": False, "message": "验证码已过期，请重新获取"}
    if row["attempts"] >= MAX_ATTEMPTS:
        return {"ok": False, "message": "尝试次数过多，请重新获取验证码"}

    if row["code_hash"] != _hash_code(email, code):
        db.increase_code_attempts(row["id"])
        left = MAX_ATTEMPTS - row["attempts"] - 1
        return {"ok": False, "message": f"验证码不正确，还可尝试 {max(left, 0)} 次"}

    db.use_code(row["id"])
    user = db.create_or_get_user(email, nickname=nickname)
    if nickname.strip() and nickname.strip() != user.get("nickname"):
        db.update_user_nickname(user["id"], nickname)
        user = db.get_user(user["id"]) or user
    db.touch_login(user["id"])
    return {"ok": True, "user": user}


def current_user() -> dict | None:
    """从 session_state 获取当前登录用户（同时校验数据库中的用户是否有效）。"""
    user_id = st.session_state.get("auth_user_id")
    if not user_id:
        return None
    user = db.get_user(int(user_id))
    if not user:
        st.session_state.pop("auth_user_id", None)
        return None
    return user


def login_session(user: dict) -> None:
    """写入登录态并清理登录流程中的临时状态。"""
    st.session_state["auth_user_id"] = user["id"]
    for key in ("login_sent_email", "login_notice", "login_demo_code", "login_error"):
        st.session_state.pop(key, None)


def logout() -> None:
    """退出登录：清空会话状态。"""
    st.session_state.clear()
