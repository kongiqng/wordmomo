"""SMTP 邮件发送（登录验证码）。"""
from __future__ import annotations

import smtplib
from email.header import Header
from email.mime.text import MIMEText
from email.utils import formataddr

from .config import smtp_config


def send_verification_email(to_email: str, code: str) -> tuple[bool, str]:
    """通过 SMTP 发送 6 位验证码邮件，返回 (是否成功, 说明)。"""
    cfg = smtp_config()
    if not cfg["configured"]:
        return False, "SMTP 未配置"

    html = f"""
    <div style="max-width:480px;margin:0 auto;padding:28px;border-radius:16px;
                background:linear-gradient(135deg,#1e1b4b,#4c1d95);color:#f5f3ff;
                font-family:'Microsoft YaHei',Arial,sans-serif;">
      <h2 style="margin:0 0 12px;font-size:20px;">🎧 WordMomo · AI 智能陪伴</h2>
      <p style="margin:0 0 16px;font-size:14px;color:#d8d0ff;">你正在登录 AI 智能陪伴网页，本次登录验证码为：</p>
      <div style="font-size:34px;font-weight:800;letter-spacing:10px;text-align:center;
                  padding:14px 0;border-radius:12px;background:rgba(255,255,255,.12);">{code}</div>
      <p style="margin:16px 0 0;font-size:12px;color:#a5a0c0;">
        验证码 5 分钟内有效，请勿泄露给他人。如非本人操作，请忽略本邮件。
      </p>
    </div>
    """
    msg = MIMEText(html, "html", "utf-8")
    msg["Subject"] = Header("【WordMomo AI 陪伴】登录验证码", "utf-8")
    msg["From"] = formataddr((str(Header("WordMomo AI 陪伴", "utf-8")), cfg["sender"]))
    msg["To"] = to_email

    try:
        if cfg["use_ssl"]:
            server = smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=15)
        else:
            server = smtplib.SMTP(cfg["host"], cfg["port"], timeout=15)
            server.starttls()
        try:
            server.login(cfg["user"], cfg["password"])
            server.sendmail(cfg["sender"], [to_email], msg.as_string())
        finally:
            server.quit()
        return True, "验证码邮件已发送"
    except Exception as exc:  # noqa: BLE001 - 将 SMTP 异常转为可读提示
        return False, f"邮件发送失败：{exc}"
