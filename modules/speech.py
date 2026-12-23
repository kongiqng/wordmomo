"""硅基流动语音服务：CosyVoice2 语音合成（TTS）与录音克隆「我的音色」。"""
from __future__ import annotations

import io
import wave

import requests

from .config import setting

API_BASE = "https://api.siliconflow.cn/v1"
TTS_MODEL = "FunAudioLLM/CosyVoice2-0.5B"
# 录音克隆时让用户照念的固定朗读稿（参考文本必须与录音内容一致）
CLONE_READ_TEXT = "今天天气真不错，我们一起去公园散散步吧。希望你每天都开开心心的。"
MAX_CLONE_SECONDS = 30.0


def siliconflow_key() -> str:
    """硅基流动 API Key：优先界面会话里临时填写的，其次 Secrets / 环境变量 SILICONFLOW_API_KEY。"""
    try:
        import streamlit as st

        sess = str(st.session_state.get("sf_api_key") or "").strip()
    except Exception:
        sess = ""
    return sess or setting("SILICONFLOW_API_KEY").strip()


def is_configured() -> bool:
    return bool(siliconflow_key())


def _headers() -> dict:
    key = siliconflow_key()
    if not key:
        raise RuntimeError("未配置硅基流动 API Key（SILICONFLOW_API_KEY）")
    return {"Authorization": f"Bearer {key}"}


def _error_detail(resp) -> str:
    """把硅基流动 API 的错误响应转成简短中文提示。"""
    msg = ""
    try:
        data = resp.json()
        if isinstance(data, dict):
            msg = str(data.get("message") or data.get("error") or "")
    except ValueError:
        msg = str(getattr(resp, "text", "") or "").strip()
    msg = msg[:160]
    if resp.status_code == 401:
        return "API Key 无效或已过期（401）"
    if resp.status_code == 403 or "实名" in msg or "real" in msg.lower():
        return "需要先在硅基流动控制台完成实名认证后才能使用音色克隆" + (
            f"：{msg}" if msg else ""
        )
    return f"HTTP {resp.status_code}" + (f"：{msg}" if msg else "")


def wav_duration(data: bytes) -> float:
    """解析 wav 时长（秒）；非 wav / 解析失败返回 0。"""
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            rate = w.getframerate() or 0
            return (w.getnframes() / float(rate)) if rate else 0.0
    except Exception:
        return 0.0


def clone_voice(audio_bytes: bytes, filename: str, text: str, custom_name: str) -> dict:
    """上传参考录音创建「我的音色」。返回 {'ok': bool, 'uri': str, 'message': str}。"""
    if not audio_bytes:
        return {"ok": False, "uri": "", "message": "没有收到录音数据，请先录音"}
    t = " ".join(str(text or "").split())
    if not t:
        return {"ok": False, "uri": "", "message": "缺少朗读稿文字：参考文本需与录音内容一致"}
    dur = wav_duration(audio_bytes)
    if dur > MAX_CLONE_SECONDS:
        return {
            "ok": False,
            "uri": "",
            "message": f"录音 {dur:.0f} 秒太长了：参考音频需小于 30 秒（建议 8~10 秒），请重录",
        }
    name = "".join(ch for ch in str(custom_name or "") if ch.isalnum())[:20] or "myvoice"
    try:
        headers = _headers()
    except RuntimeError as exc:
        return {"ok": False, "uri": "", "message": str(exc)}
    try:
        resp = requests.post(
            f"{API_BASE}/uploads/audio/voice",
            headers=headers,
            files={"file": (filename or "voice.wav", audio_bytes, "application/octet-stream")},
            data={"model": TTS_MODEL, "customName": name, "text": t},
            timeout=120,
        )
    except requests.RequestException as exc:
        return {"ok": False, "uri": "", "message": f"上传失败：{exc}"}
    if resp.status_code == 200:
        try:
            uri = str((resp.json() or {}).get("uri") or "")
        except ValueError:
            uri = ""
        if uri:
            return {"ok": True, "uri": uri, "message": "音色创建成功"}
        return {"ok": False, "uri": "", "message": f"创建失败：返回内容异常 {str(resp.text)[:120]}"}
    return {"ok": False, "uri": "", "message": f"创建音色失败：{_error_detail(resp)}"}


def synthesize(text: str, voice_uri: str, speed: float = 1.0) -> bytes:
    """用指定音色（系统预置 / 克隆 uri）合成 mp3 语音，返回音频字节。"""
    txt = str(text or "").strip()
    if not txt:
        return b""
    try:
        sp = float(speed)
    except (TypeError, ValueError):
        sp = 1.0
    sp = max(0.25, min(4.0, sp))
    resp = requests.post(
        f"{API_BASE}/audio/speech",
        headers=_headers(),
        json={
            "model": TTS_MODEL,
            "voice": voice_uri,
            "input": txt,
            "response_format": "mp3",
            "speed": sp,
        },
        timeout=60,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"语音合成失败：{_error_detail(resp)}")
    return resp.content


def delete_voice(voice_uri: str) -> bool:
    """删除云端克隆音色（失败返回 False，不影响本地解绑）。"""
    if not voice_uri:
        return False
    try:
        resp = requests.post(
            f"{API_BASE}/audio/voice/deletions",
            headers=_headers(),
            json={"uri": voice_uri},
            timeout=30,
        )
        return resp.status_code == 200
    except Exception:
        return False
