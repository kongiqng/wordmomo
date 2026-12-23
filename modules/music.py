"""音乐模块：内置开放授权歌曲、上传处理、LRC 歌词读取、播放器 HTML 构建。

内置歌曲说明：
- 全部为真人 / AI 歌手演唱的正版歌曲，来自 Wikimedia Commons；
- 授权均为 CC BY / CC BY-SA / CC0（允许免费使用与再分发，CC BY 系需署名）；
- 署名信息展示在应用内「音乐版权与署名」面板和 README 中。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import quote

from . import db
from .config import (
    BUILTIN_DIR,
    MAX_AUDIO_MB,
    MAX_LRC_KB,
    MUSIC_DIR,
    STATIC_BUILTIN_URL,
    STATIC_MUSIC_URL,
)
from .player_template import PLAYER_TEMPLATE

AUDIO_EXTS = {".mp3", ".wav", ".ogg", ".m4a", ".flac"}
LYRIC_EXTS = {".lrc", ".txt"}

# 内置歌曲清单（文件位于 static/builtin/，随仓库一起发布）
BUILTIN_TRACKS: list[dict] = [
    {
        "filename": "i_will_remember.mp3",
        "title": "I Will Remember",
        "artist": "Syntharia",
        "mood": "night",
        "accent": "#8b5cf6",
        "license": "CC BY 3.0",
        "license_url": "https://creativecommons.org/licenses/by/3.0/",
        "source_url": "https://commons.wikimedia.org/wiki/File:Syntharia_-_I_Will_Remember_(song_about_Internet_%26_data_collection_%26_AI_realized_with_suno_AI).opus",
    },
    {
        "filename": "am_i_just_a_mimic.mp3",
        "title": "Am I Just A Mimic",
        "artist": "Syntharia",
        "mood": "focus",
        "accent": "#3b82f6",
        "license": "CC BY 3.0",
        "license_url": "https://creativecommons.org/licenses/by/3.0/",
        "source_url": "https://commons.wikimedia.org/wiki/File:Syntharia_-_Am_I_Just_A_Mimic_(made_with_Suno_AI).opus",
    },
    {
        "filename": "scarborough_fair.mp3",
        "title": "Scarborough Fair",
        "artist": "Makemi",
        "mood": "morning",
        "accent": "#22d3ee",
        "license": "CC BY-SA 3.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/3.0/",
        "source_url": "https://commons.wikimedia.org/wiki/File:Scarborough_Fair.ogg",
    },
    {
        "filename": "ailsas_lullaby.mp3",
        "title": "Ailsa's Lullaby (Vocal)",
        "artist": "Axletree",
        "mood": "sleep",
        "accent": "#a78bfa",
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "source_url": "https://commons.wikimedia.org/wiki/File:Axletree_-_02_-_Ailsas_Lullaby_Vocal_Version.ogg",
    },
    {
        "filename": "my_god_is_science.mp3",
        "title": "My God Is Science",
        "artist": "Syntharia",
        "mood": "healing",
        "accent": "#ec4899",
        "license": "CC BY 3.0",
        "license_url": "https://creativecommons.org/licenses/by/3.0/",
        "source_url": "https://commons.wikimedia.org/wiki/File:Syntharia_-_My_God_Is_Science_(realized_with_Suno_AI).opus",
    },
    {
        "filename": "everybody_up.mp3",
        "title": "Everybody Up",
        "artist": "Sascha Ende",
        "mood": "energy",
        "accent": "#f59e0b",
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "source_url": "https://commons.wikimedia.org/wiki/File:Everybody_Up_by_Sascha_Ende.mp3",
    },
    {
        "filename": "monkeys_at_typewriters.mp3",
        "title": "Monkeys At Typewriters",
        "artist": "Sj",
        "mood": "fun",
        "accent": "#fb7185",
        "license": "CC0 1.0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "source_url": "https://commons.wikimedia.org/wiki/File:Monkeys_At_Typewriters.mp3",
    },
]


# ---------------------------------------------------------------------------
# 内置歌曲同步
# ---------------------------------------------------------------------------

def ensure_builtin_songs() -> None:
    """确保内置歌曲的数据库记录存在且元数据最新（幂等），并清理旧版合成示例曲。"""
    # 清理上一版的合成示例曲（starry_night.wav 纯音乐）
    old = db.get_song_by_filename("starry_night.wav")
    if old and old.get("is_builtin"):
        db.delete_song(old["id"])
        for leftover in ("starry_night.wav", "starry_night.lrc"):
            p = MUSIC_DIR / leftover
            if p.is_file():
                p.unlink()

    for track in BUILTIN_TRACKS:
        lrc_name = f"{Path(track['filename']).stem}.lrc"
        has_lrc = (BUILTIN_DIR / lrc_name).is_file()
        existing = db.get_song_by_filename(track["filename"])
        if existing:
            db.update_song_meta(
                existing["id"],
                title=track["title"],
                artist=track["artist"],
                mood=track["mood"],
                accent=track["accent"],
                lrc_filename=lrc_name if has_lrc else existing.get("lrc_filename"),
                is_builtin=1,
            )
        else:
            db.add_song(
                title=track["title"],
                artist=track["artist"],
                filename=track["filename"],
                lrc_filename=lrc_name if has_lrc else None,
                uploaded_by=None,
                is_builtin=1,
                mood=track["mood"],
                accent=track["accent"],
            )


# ---------------------------------------------------------------------------
# 播放器辅助
# ---------------------------------------------------------------------------

def build_audio_url(filename: str, is_builtin: bool = False) -> str:
    """生成音频在 Streamlit 静态服务下的相对地址。"""
    prefix = STATIC_BUILTIN_URL if is_builtin else STATIC_MUSIC_URL
    return f"{prefix}/{quote(filename)}"


def read_lrc(lrc_filename: str | None) -> str:
    """读取歌词文件文本（先查内置目录，再查上传目录），兼容 utf-8 / gb18030。"""
    if not lrc_filename:
        return ""
    name = Path(lrc_filename).name
    path = None
    for base in (BUILTIN_DIR, MUSIC_DIR):
        candidate = base / name
        if candidate.is_file():
            path = candidate
            break
    if path is None:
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


def build_player_html(
    songs: list[dict],
    fav_ids: set[int] | None = None,
    start_id: int | str | None = None,
    autoplay: bool = False,
    nonce: int | str | None = None,
    extra_tracks: list[dict] | None = None,
) -> str:
    """构建歌单播放器 HTML：整份曲库一次性注入，播放/切歌/歌词均在 iframe 内完成。

    extra_tracks 为临时附加的在线曲目（如在线搜歌结果），字段需含 id/title/artist/url。
    """
    fav = fav_ids or set()
    tracks = []
    for s in songs:
        tracks.append(
            {
                "id": s["id"],
                "title": s["title"],
                "artist": s["artist"],
                "url": build_audio_url(s["filename"], bool(s.get("is_builtin"))),
                "lrc": read_lrc(s.get("lrc_filename")),
                "accent": s.get("accent") or "#8b5cf6",
                "mood": s.get("mood") or "chill",
                "fav": s["id"] in fav,
            }
        )
    for ext in extra_tracks or []:
        tracks.append(
            {
                "id": ext.get("id"),
                "title": ext.get("title") or "在线歌曲",
                "artist": ext.get("artist") or "在线来源",
                "url": ext.get("url") or "",
                "lrc": ext.get("lrc") or "",
                "accent": ext.get("accent") or "#38bdf8",
                "mood": ext.get("mood") or "online",
                "fav": False,
            }
        )
    config = {
        "tracks": tracks,
        "start": start_id if start_id is not None else (tracks[0]["id"] if tracks else 0),
        "autoplay": bool(autoplay),
        "nonce": str(nonce) if nonce is not None else "",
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
            mood="upload",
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
    """删除用户上传歌曲对应的磁盘文件（内置歌曲不可删除，歌词被其它歌曲引用时保留）。"""
    if song.get("is_builtin"):
        return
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
