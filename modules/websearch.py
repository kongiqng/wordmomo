"""在线搜歌：从 Wikimedia Commons 检索开放授权音频（CC / 公有领域）。

只使用官方公开的 MediaWiki API，结果全部带许可信息与来源页，可直接通过
upload.wikimedia.org 的原始文件地址在线播放（无版权风险）。
"""
from __future__ import annotations

import html
import json
import re
import urllib.parse
import urllib.request

API_URL = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = (
    "WordMomoBot/1.0 (https://github.com/kongiqng/wordmomo; "
    "kongiqng@users.noreply.github.com) urllib"
)

ALLOWED_MIME = {
    "audio/mpeg",
    "audio/ogg",
    "audio/opus",
    "audio/wav",
    "audio/x-wav",
    "audio/flac",
    "audio/webm",
    "application/ogg",
}
AUDIO_EXTS = {".mp3", ".ogg", ".oga", ".opus", ".wav", ".flac"}

_TAG_RE = re.compile(r"<[^>]+>")


def _clean_html(text: str) -> str:
    text = _TAG_RE.sub("", text or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _api_get(params: dict) -> dict:
    url = API_URL + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def search_audio(query: str, limit: int = 8) -> list[dict]:
    """按关键词搜索开放授权音频。

    返回 [{id,title,artist,url,license,source_url,accent,mood}]；
    网络/解析异常会向上抛出，由调用方展示友好提示。
    """
    q = (query or "").strip()
    if not q:
        return []
    data = _api_get(
        {
            "action": "query",
            "format": "json",
            "formatversion": "2",
            "generator": "search",
            "gsrnamespace": "6",
            "gsrlimit": str(max(1, min(limit, 20))),
            "gsrsearch": f"filetype:audio {q}",
            "prop": "imageinfo",
            "iiprop": "url|mime|extmetadata",
        }
    )
    pages = (data.get("query") or {}).get("pages") or []
    results: list[dict] = []
    for page in pages:
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        mime = (info.get("mime") or "").lower()
        url = info.get("url") or ""
        title_raw = page.get("title") or ""
        tail = url.rsplit("/", 1)[-1]
        ext = ("." + tail.rsplit(".", 1)[-1].lower()) if "." in tail else ""
        if mime not in ALLOWED_MIME and ext not in AUDIO_EXTS:
            continue
        if not url.startswith("https://upload.wikimedia.org/"):
            continue
        meta = info.get("extmetadata") or {}

        def _meta(key: str) -> str:
            value = meta.get(key) or {}
            return _clean_html(str(value.get("value") or ""))

        title = title_raw[5:] if title_raw.startswith("File:") else title_raw
        title = re.sub(r"\.(mp3|ogg|oga|opus|wav|flac)$", "", title, flags=re.I)
        artist = _meta("Artist") or "Wikimedia Commons 作者"
        if len(artist) > 40:
            artist = artist[:38] + "…"
        results.append(
            {
                "id": f"web-{page.get('pageid')}",
                "title": title,
                "artist": artist,
                "url": url,
                "license": _meta("LicenseShortName") or "开放许可",
                "source_url": info.get("descriptionurl")
                or (
                    "https://commons.wikimedia.org/wiki/"
                    + urllib.parse.quote(title_raw.replace(" ", "_"))
                ),
                "accent": "#38bdf8",
                "mood": "online",
            }
        )
        if len(results) >= limit:
            break
    return results
