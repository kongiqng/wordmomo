"""音乐模块：示例曲目生成、上传处理、LRC 歌词读取、播放器 HTML 构建。"""
from __future__ import annotations

import array
import json
import math
import re
import wave
from pathlib import Path
from urllib.parse import quote

from . import db
from .config import MAX_AUDIO_MB, MAX_LRC_KB, MUSIC_DIR, STATIC_MUSIC_URL
from .player_template import PLAYER_TEMPLATE

AUDIO_EXTS = {".mp3", ".wav", ".ogg", ".m4a", ".flac"}
LYRIC_EXTS = {".lrc", ".txt"}

DEMO_AUDIO = "starry_night.wav"
DEMO_LRC = "starry_night.lrc"
DEMO_TITLE = "星夜漫游"
DEMO_ARTIST = "WordMomo Studio"
DEMO_LYRICS = """[ti:星夜漫游]
[ar:WordMomo Studio]
[00:00.60]《星夜漫游》
[00:03.00]晚风轻轻吹过窗台
[00:06.50]星光落在你的发梢
[00:10.00]疲惫了一天的心事
[00:13.50]都交给夜色慢慢收藏
[00:17.00]听 这段旋律在陪你
[00:20.50]把烦恼都放飞到天际
[00:24.00]明天的太阳依然会升起
[00:27.50]而此刻 我就在你身旁
[00:30.50]晚安 愿你梦里都是星光
"""


# ---------------------------------------------------------------------------
# 内置示例曲目（用标准库合成一段轻柔旋律，保证开箱即用）
# ---------------------------------------------------------------------------

def _write_demo_wav(path: Path, seconds: float = 32.0, sr: int = 22050) -> None:
    """合成一段 C-G-Am-F 和弦进行的轻柔旋律 WAV。"""
    chords = [
        (261.63, 329.63, 392.00),  # C
        (196.00, 246.94, 293.66),  # G
        (220.00, 261.63, 329.63),  # Am
        (174.61, 220.00, 261.63),  # F
    ]
    scale = [523.25, 587.33, 659.25, 783.99, 880.00]  # C D E G A
    pattern = [0, 2, 4, 2, 1, 3, 4, 2]
    bar = 4.0
    n_bars = int(seconds / bar)
    total = int(sr * seconds)
    two_pi = 2 * math.pi
    samples = array.array("h")

    for idx in range(total):
        t = idx / sr
        bar_i = min(int(t / bar), n_bars - 1)
        lt = t - bar_i * bar
        chord = chords[bar_i % 4]
        env = min(1.0, lt / 0.6, (bar - lt) / 0.6)

        sample = 0.0
        for freq in chord:
            sample += 0.085 * math.sin(two_pi * freq * t)
        sample += 0.16 * math.sin(two_pi * (chord[0] / 2.0) * t)

        note_i = min(int(lt / 0.5), 7)
        nlt = lt - note_i * 0.5
        mf = scale[(pattern[(bar_i * 8 + note_i) % 8] + bar_i) % 5]
        menv = math.exp(-5.0 * nlt) * min(1.0, nlt * 40.0)
        sample += 0.14 * menv * math.sin(two_pi * mf * t + 0.3 * math.sin(two_pi * 5.0 * t))

        sample *= env
        if sample > 1.0:
            sample = 1.0
        elif sample < -1.0:
            sample = -1.0
        samples.append(int(sample * 32000))

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(samples.tobytes())


def ensure_builtin_song() -> None:
    """确保示例歌曲（音频 + 歌词 + 数据库记录）存在。"""
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    wav_path = MUSIC_DIR / DEMO_AUDIO
    lrc_path = MUSIC_DIR / DEMO_LRC
    if not wav_path.exists():
        _write_demo_wav(wav_path)
    if not lrc_path.exists():
        lrc_path.write_text(DEMO_LYRICS, encoding="utf-8")
    if not db.get_song_by_filename(DEMO_AUDIO):
        db.add_song(
            title=DEMO_TITLE,
            artist=DEMO_ARTIST,
            filename=DEMO_AUDIO,
            lrc_filename=DEMO_LRC,
            uploaded_by=None,
            is_builtin=1,
        )


# ---------------------------------------------------------------------------
# 播放器辅助
# ---------------------------------------------------------------------------

def build_audio_url(filename: str) -> str:
    """生成音频在 Streamlit 静态服务下的相对地址。"""
    return f"{STATIC_MUSIC_URL}/{quote(filename)}"


def read_lrc(lrc_filename: str | None) -> str:
    """读取歌词文件文本，自动兼容 utf-8 / gb18030 编码。"""
    if not lrc_filename:
        return ""
    path = MUSIC_DIR / Path(lrc_filename).name
    if not path.is_file():
        return ""
    data = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="ignore")


def has_timed_lyrics(text: str) -> bool:
    """粗略判断歌词是否带 [mm:ss] 时间轴。"""
    return bool(re.search(r"\[\d{1,3}:\d{1,2}(?:[.:]\d{1,3})?\]", text or ""))


def build_player_html(song: dict, lrc_text: str) -> str:
    """构建内嵌播放器 HTML（标题、艺术家、音频地址、歌词通过 JSON 注入）。"""
    config = {
        "title": song["title"],
        "artist": song["artist"],
        "url": build_audio_url(song["filename"]),
        "lrc": lrc_text or "",
    }
    payload = (
        json.dumps(config, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    return PLAYER_TEMPLATE.replace("__PLAYER_CONFIG__", payload)


# ---------------------------------------------------------------------------
# 上传与删除
# ---------------------------------------------------------------------------

def _clean_name(name: str) -> str:
    base = Path(str(name).replace("\\", "/")).name.strip()
    base = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", base)
    return base.strip(". ") or "unnamed"


def _unique_audio_path(filename: str) -> Path:
    candidate = MUSIC_DIR / filename
    if not candidate.exists():
        return candidate
    stem, suffix = candidate.stem, candidate.suffix
    i = 2
    while True:
        cand = MUSIC_DIR / f"{stem}_{i}{suffix}"
        if not cand.exists():
            return cand
        i += 1


def save_uploads(files: list[tuple[str, bytes]], user_id: int, artist: str = "") -> list[tuple[str, str]]:
    """保存上传的音频 / 歌词并写入数据库。

    files: [(原文件名, 文件内容 bytes), ...]
    返回 [(level, message), ...]，level 为 success / info / error。
    """
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    messages: list[tuple[str, str]] = []
    audio_files: list[tuple[str, str, str, bytes]] = []
    lyric_files: list[tuple[str, str, bytes]] = []

    for name, data in files:
        clean = _clean_name(name)
        ext = Path(clean).suffix.lower()
        if ext in AUDIO_EXTS:
            if len(data) > MAX_AUDIO_MB * 1024 * 1024:
                messages.append(("error", f"《{clean}》超过 {MAX_AUDIO_MB}MB 限制，已跳过"))
                continue
            audio_files.append((clean, Path(clean).stem, ext, data))
        elif ext in LYRIC_EXTS:
            if len(data) > MAX_LRC_KB * 1024:
                messages.append(("error", f"《{clean}》歌词文件过大，已跳过"))
                continue
            lyric_files.append((clean, Path(clean).stem, data))
        else:
            messages.append(("error", f"不支持的文件类型：{clean}"))

    lyric_by_stem: dict[str, bytes] = {}
    for _clean, stem, data in lyric_files:
        lyric_by_stem.setdefault(stem, data)

    paired_lyric_stems: set[str] = set()
    artist_name = artist.strip() or "未知艺术家"

    # 1) 保存音频
    for _clean, stem, ext, data in audio_files:
        target = _unique_audio_path(f"{stem}{ext}")
        target.write_bytes(data)
        actual_stem = target.stem

        lrc_name: str | None = None
        if stem in lyric_by_stem:
            lrc_name = f"{actual_stem}.lrc"
            (MUSIC_DIR / lrc_name).write_bytes(lyric_by_stem[stem])
            paired_lyric_stems.add(stem)
        elif (MUSIC_DIR / f"{actual_stem}.lrc").exists():
            lrc_name = f"{actual_stem}.lrc"

        db.add_song(
            title=stem,
            artist=artist_name,
            filename=target.name,
            lrc_filename=lrc_name,
            uploaded_by=user_id,
        )
        tip = f"已添加歌曲《{stem}》" + ("（含同步歌词）" if lrc_name else "（暂无歌词）")
        messages.append(("success", tip))

    # 2) 处理未配对的歌词：绑定同名的已有歌曲
    for clean, stem, data in lyric_files:
        if stem in paired_lyric_stems:
            continue
        lrc_name = f"{stem}.lrc"
        (MUSIC_DIR / lrc_name).write_bytes(data)
        matched = next(
            (s for s in db.list_songs() if Path(s["filename"]).stem == stem), None
        )
        if matched:
            db.update_song_lrc(matched["id"], lrc_name)
            messages.append(("success", f"已为《{matched['title']}》更新歌词"))
        else:
            messages.append(
                ("info", f"歌词《{clean}》已保存，上传同名音频即可自动匹配")
            )
    return messages


def remove_song_files(song: dict) -> None:
    """删除歌曲对应的磁盘文件（被其它歌曲引用的歌词文件保留）。"""
    remaining = [s for s in db.list_songs() if s["id"] != song["id"]]
    used_audio = {s["filename"] for s in remaining}
    used_lrcs = {s["lrc_filename"] for s in remaining if s.get("lrc_filename")}

    def _safe_unlink(name: str | None) -> None:
        if not name:
            return
        path = MUSIC_DIR / Path(name).name
        if path.is_file():
            path.unlink()

    if song["filename"] not in used_audio:
        _safe_unlink(song["filename"])
    lrc = song.get("lrc_filename")
    if lrc and lrc not in used_lrcs:
        _safe_unlink(lrc)
