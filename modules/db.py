"""SQLite 数据库访问层：用户、验证码、聊天记录、设置、歌曲、收藏。"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from .config import DB_PATH, STORAGE_DIR

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    nickname TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS login_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    code_hash TEXT NOT NULL,
    expires_at REAL NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    used INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_settings (
    user_id INTEGER PRIMARY KEY,
    companion_name TEXT NOT NULL DEFAULT '小暖',
    companion_trait TEXT NOT NULL DEFAULT '温柔体贴的邻家大姐姐，善于倾听和安慰，说话温暖，偶尔可爱俏皮',
    reply_style TEXT NOT NULL DEFAULT '简短自然，每次回复不超过 80 字，多用共情和鼓励',
    voice_reply INTEGER NOT NULL DEFAULT 0,
    voice_name TEXT NOT NULL DEFAULT '',
    voice_rate REAL NOT NULL DEFAULT 1.0,
    voice_clone_uri TEXT NOT NULL DEFAULT '',
    voice_clone_name TEXT NOT NULL DEFAULT '',
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS songs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    artist TEXT NOT NULL DEFAULT '未知艺术家',
    filename TEXT NOT NULL UNIQUE,
    lrc_filename TEXT,
    uploaded_by INTEGER,
    is_builtin INTEGER NOT NULL DEFAULT 0,
    mood TEXT NOT NULL DEFAULT 'chill',
    accent TEXT NOT NULL DEFAULT '#8b5cf6',
    play_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS favorites (
    user_id INTEGER NOT NULL,
    song_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (user_id, song_id)
);

CREATE INDEX IF NOT EXISTS idx_chat_user ON chat_messages(user_id, id);
CREATE INDEX IF NOT EXISTS idx_codes_email ON login_codes(email, id);
"""

DEFAULT_SETTINGS = {
    "companion_name": "小暖",
    "companion_trait": "温柔体贴的邻家大姐姐，善于倾听和安慰，说话温暖，偶尔可爱俏皮",
    "reply_style": "简短自然，每次回复不超过 80 字，多用共情和鼓励",
    "voice_reply": 0,
    "voice_name": "",
    "voice_rate": 1.0,
    "voice_clone_uri": "",
    "voice_clone_name": "",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _connect() -> sqlite3.Connection:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def init_db() -> None:
    """初始化数据库表结构（幂等），并为旧库补齐新增列。"""
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(songs)")}
        if "mood" not in cols:
            conn.execute("ALTER TABLE songs ADD COLUMN mood TEXT NOT NULL DEFAULT 'chill'")
        if "accent" not in cols:
            conn.execute("ALTER TABLE songs ADD COLUMN accent TEXT NOT NULL DEFAULT '#8b5cf6'")
        setting_cols = {r["name"] for r in conn.execute("PRAGMA table_info(user_settings)")}
        if "voice_reply" not in setting_cols:
            conn.execute(
                "ALTER TABLE user_settings ADD COLUMN voice_reply INTEGER NOT NULL DEFAULT 0"
            )
        if "voice_name" not in setting_cols:
            conn.execute(
                "ALTER TABLE user_settings ADD COLUMN voice_name TEXT NOT NULL DEFAULT ''"
            )
        if "voice_rate" not in setting_cols:
            conn.execute(
                "ALTER TABLE user_settings ADD COLUMN voice_rate REAL NOT NULL DEFAULT 1.0"
            )
        if "voice_clone_uri" not in setting_cols:
            conn.execute(
                "ALTER TABLE user_settings ADD COLUMN voice_clone_uri TEXT NOT NULL DEFAULT ''"
            )
        if "voice_clone_name" not in setting_cols:
            conn.execute(
                "ALTER TABLE user_settings ADD COLUMN voice_clone_name TEXT NOT NULL DEFAULT ''"
            )


# ---------------------------------------------------------------------------
# 用户
# ---------------------------------------------------------------------------

def get_user(user_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _row(row)


def get_user_by_email(email: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return _row(row)


def create_or_get_user(email: str, nickname: str = "") -> dict[str, Any]:
    """邮箱不存在则自动注册，存在则直接返回（验证码登录即注册）。"""
    email = email.strip().lower()
    user = get_user_by_email(email)
    if user:
        return user
    default_nick = nickname.strip() or email.split("@")[0]
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO users (email, nickname, created_at) VALUES (?, ?, ?)",
            (email, default_nick, utc_now()),
        )
    user = get_user_by_email(email)
    assert user is not None
    return user


def update_user_nickname(user_id: int, nickname: str) -> None:
    nickname = nickname.strip()
    if not nickname:
        return
    with get_conn() as conn:
        conn.execute("UPDATE users SET nickname = ? WHERE id = ?", (nickname, user_id))


def touch_login(user_id: int) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (utc_now(), user_id))


# ---------------------------------------------------------------------------
# 登录验证码
# ---------------------------------------------------------------------------

def create_login_code(email: str, code_hash: str, expires_at: float, created_at: float) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO login_codes (email, code_hash, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (email, code_hash, expires_at, created_at),
        )


def get_latest_code(email: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM login_codes WHERE email = ? ORDER BY id DESC LIMIT 1", (email,)
        ).fetchone()
    return _row(row)


def increase_code_attempts(code_id: int) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE login_codes SET attempts = attempts + 1 WHERE id = ?", (code_id,))


def use_code(code_id: int) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE login_codes SET used = 1 WHERE id = ?", (code_id,))


# ---------------------------------------------------------------------------
# 聊天记录
# ---------------------------------------------------------------------------

def add_chat_message(user_id: int, role: str, content: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO chat_messages (user_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (user_id, role, content, utc_now()),
        )


def get_chat_messages(user_id: int, limit: int = 100) -> list[dict[str, Any]]:
    """返回最近 limit 条消息，按时间从旧到新排列。"""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT * FROM (
                   SELECT * FROM chat_messages WHERE user_id = ? ORDER BY id DESC LIMIT ?
               ) ORDER BY id ASC""",
            (user_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def count_chat_messages(user_id: int) -> int:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM chat_messages WHERE user_id = ?", (user_id,)
        ).fetchone()
    return int(row["n"])


def clear_chat_messages(user_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM chat_messages WHERE user_id = ?", (user_id,))


# ---------------------------------------------------------------------------
# 陪伴人设设置
# ---------------------------------------------------------------------------

def get_settings(user_id: int) -> dict[str, Any]:
    """读取用户陪伴设置，不存在时写入默认设置。"""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,)).fetchone()
        if row is None:
            conn.execute(
                """INSERT INTO user_settings (user_id, companion_name, companion_trait, reply_style, updated_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    user_id,
                    DEFAULT_SETTINGS["companion_name"],
                    DEFAULT_SETTINGS["companion_trait"],
                    DEFAULT_SETTINGS["reply_style"],
                    utc_now(),
                ),
            )
    if row is not None:
        return dict(row)
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,)).fetchone()
    return dict(row)


def update_voice_reply(user_id: int, enabled: bool) -> None:
    """设置是否开启 AI 人声回复（浏览器语音朗读 AI 回复）。"""
    get_settings(user_id)  # 确保记录存在
    with get_conn() as conn:
        conn.execute(
            "UPDATE user_settings SET voice_reply = ?, updated_at = ? WHERE user_id = ?",
            (1 if enabled else 0, utc_now(), user_id),
        )


def update_voice_pref(user_id: int, voice_name: str, voice_rate: float) -> None:
    """保存 AI 人声回复的音色偏好与语速。"""
    get_settings(user_id)  # 确保记录存在
    try:
        rate = float(voice_rate)
    except (TypeError, ValueError):
        rate = 1.0
    rate = max(0.6, min(1.6, rate))
    with get_conn() as conn:
        conn.execute(
            "UPDATE user_settings SET voice_name = ?, voice_rate = ?, updated_at = ? WHERE user_id = ?",
            (str(voice_name or "").strip()[:32], rate, utc_now(), user_id),
        )


def update_voice_clone(user_id: int, uri: str, name: str = "") -> None:
    """保存 / 清除录音克隆的「我的音色」（uri 为空表示清除）。"""
    get_settings(user_id)  # 确保记录存在
    with get_conn() as conn:
        conn.execute(
            "UPDATE user_settings SET voice_clone_uri = ?, voice_clone_name = ?, updated_at = ? "
            "WHERE user_id = ?",
            (str(uri or "").strip()[:200], str(name or "").strip()[:32], utc_now(), user_id),
        )


def update_settings(user_id: int, companion_name: str, companion_trait: str, reply_style: str) -> None:
    get_settings(user_id)  # 确保记录存在
    with get_conn() as conn:
        conn.execute(
            """UPDATE user_settings
               SET companion_name = ?, companion_trait = ?, reply_style = ?, updated_at = ?
               WHERE user_id = ?""",
            (
                companion_name.strip() or DEFAULT_SETTINGS["companion_name"],
                companion_trait.strip() or DEFAULT_SETTINGS["companion_trait"],
                reply_style.strip() or DEFAULT_SETTINGS["reply_style"],
                utc_now(),
                user_id,
            ),
        )


# ---------------------------------------------------------------------------
# 歌曲 / 收藏
# ---------------------------------------------------------------------------

def list_songs() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM songs ORDER BY is_builtin DESC, id ASC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_song(song_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM songs WHERE id = ?", (song_id,)).fetchone()
    return _row(row)


def get_song_by_filename(filename: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM songs WHERE filename = ?", (filename,)).fetchone()
    return _row(row)


def add_song(
    title: str,
    artist: str,
    filename: str,
    lrc_filename: str | None = None,
    uploaded_by: int | None = None,
    is_builtin: int = 0,
    mood: str = "chill",
    accent: str = "#8b5cf6",
) -> dict[str, Any]:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO songs
                   (title, artist, filename, lrc_filename, uploaded_by, is_builtin, mood, accent, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (title, artist, filename, lrc_filename, uploaded_by, is_builtin, mood, accent, utc_now()),
        )
    song = get_song_by_filename(filename)
    assert song is not None
    return song


def update_song_meta(song_id: int, **fields: Any) -> None:
    """更新歌曲元数据（仅允许白名单字段）。"""
    allowed = {"title", "artist", "lrc_filename", "mood", "accent", "is_builtin"}
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return
    cols = ", ".join(f"{k} = ?" for k in updates)
    with get_conn() as conn:
        conn.execute(f"UPDATE songs SET {cols} WHERE id = ?", (*updates.values(), song_id))


def update_song_lrc(song_id: int, lrc_filename: str | None) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE songs SET lrc_filename = ? WHERE id = ?", (lrc_filename, song_id))


def increment_play(song_id: int) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE songs SET play_count = play_count + 1 WHERE id = ?", (song_id,))


def delete_song(song_id: int) -> dict[str, Any] | None:
    """删除歌曲记录及其收藏关系，返回被删除的歌曲信息。"""
    song = get_song(song_id)
    if not song:
        return None
    with get_conn() as conn:
        conn.execute("DELETE FROM favorites WHERE song_id = ?", (song_id,))
        conn.execute("DELETE FROM songs WHERE id = ?", (song_id,))
    return song


def get_favorite_ids(user_id: int) -> set[int]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT song_id FROM favorites WHERE user_id = ?", (user_id,)
        ).fetchall()
    return {int(r["song_id"]) for r in rows}


def toggle_favorite(user_id: int, song_id: int) -> bool:
    """切换收藏状态，返回切换后是否为已收藏。"""
    with get_conn() as conn:
        exists = conn.execute(
            "SELECT 1 FROM favorites WHERE user_id = ? AND song_id = ?", (user_id, song_id)
        ).fetchone()
        if exists:
            conn.execute(
                "DELETE FROM favorites WHERE user_id = ? AND song_id = ?", (user_id, song_id)
            )
            return False
        conn.execute(
            "INSERT INTO favorites (user_id, song_id, created_at) VALUES (?, ?, ?)",
            (user_id, song_id, utc_now()),
        )
        return True
