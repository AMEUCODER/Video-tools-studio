"""IG Videos Downloader tool — scrape/rank @handle or download Reel URLs + metadata.json."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import requests

from engine.base_tool import BaseTool, ToolContext
from engine.errors import EngineError, ParamError
from engine.outputs import ToolOutput
from engine.schemas.requests import ParamSpec

_HANDLE_RE = re.compile(r"^[A-Za-z0-9._]{2,30}$")
_REEL_URL_RE = re.compile(r"https?://(?:www\.)?instagram\.com/(?:reel|p|tv)/([A-Za-z0-9_-]+)")


def clean_handle(raw: str) -> str:
    text = (raw or "").strip()
    text = re.sub(r"^https?://(?:www\.)?instagram\.com/", "", text, flags=re.I)
    text = text.split("?")[0].strip("/").lstrip("@")
    if not _HANDLE_RE.match(text):
        raise ParamError(f"Invalid Instagram username: {raw!r}")
    return text


def parse_urls_text(urls_text: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line in urls_text.splitlines():
        url = line.strip()
        if not url or url.startswith("#"):
            continue
        m = _REEL_URL_RE.search(url)
        shortcode = m.group(1) if m else url
        if shortcode in seen:
            continue
        seen.add(shortcode)
        items.append({"id": shortcode, "url": url, "views": 0, "duration": 0.0, "title": "(from urls)"})
    return items


def fetch_reels(handle: str, scan_limit: int) -> list[dict[str, Any]]:
    import instaloader

    loader = instaloader.Instaloader(
        download_pictures=False,
        download_videos=False,
        download_video_thumbnails=False,
        download_geotags=False,
        download_comments=False,
        save_metadata=False,
        quiet=True,
        max_connection_attempts=1,
        request_timeout=15.0,
    )
    try:
        profile = instaloader.Profile.from_username(loader.context, handle)
    except Exception as exc:
        raise EngineError(f"Could not load @{handle} ({exc}). Paste Reel URLs in urls_text instead.") from exc

    entries: list[dict[str, Any]] = []
    scanned = 0
    for post in profile.get_posts():
        scanned += 1
        if post.is_video:
            entries.append(
                {
                    "id": post.shortcode,
                    "url": f"https://www.instagram.com/reel/{post.shortcode}/",
                    "video_url": getattr(post, "video_url", "") or "",
                    "views": int(post.video_view_count or post.likes or 0),
                    "duration": float(post.video_duration or 0.0),
                    "title": (post.caption or "").replace("\n", " ")[:80],
                }
            )
        if scanned >= scan_limit:
            break
    entries.sort(key=lambda x: x["views"], reverse=True)
    return entries


def download_reels(
    items: list[dict[str, Any]],
    handle: str,
    out_dir: Path,
    browser: str = "none",
) -> list[dict[str, Any]]:
    import yt_dlp

    out_dir.mkdir(parents=True, exist_ok=True)
    manifest: list[dict[str, Any]] = []
    opts: dict[str, Any] = {
        "format": "bv*+ba/b",
        "merge_output_format": "mp4",
        "quiet": True,
        "no_warnings": True,
    }
    if browser and browser != "none":
        opts["cookiesfrombrowser"] = (browser,)

    ydl: yt_dlp.YoutubeDL | None = None
    try:
        for idx, item in enumerate(items, 1):
            target = out_dir / f"{handle}{idx:02d}.mp4"
            ok = False
            if item.get("video_url"):
                try:
                    with requests.get(item["video_url"], stream=True, timeout=30) as resp:
                        resp.raise_for_status()
                        with open(target, "wb") as fh:
                            for chunk in resp.iter_content(chunk_size=1024 * 256):
                                if chunk:
                                    fh.write(chunk)
                    ok = target.exists() and target.stat().st_size > 0
                except Exception:
                    ok = False

            if not ok:
                if ydl is None:
                    ydl = yt_dlp.YoutubeDL(opts)
                ydl.params["outtmpl"] = {"default": str(target)}
                try:
                    ydl.download([item["url"]])
                    ok = target.exists() and target.stat().st_size > 0
                except Exception:
                    ok = False

            if ok:
                manifest.append({"file": target.name, **{k: v for k, v in item.items() if k != "video_url"}})
    finally:
        if ydl is not None:
            ydl.close()

    (out_dir / "metadata.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


class IGDownloaderTool(BaseTool):
    name = "ig_downloader"
    label = "IG Videos Downloader"
    description = "Download & rank top-N Instagram Reels from @handle or Reel URLs into out/<handle>/."
    accepts = "none"
    produces = "json"
    params = [
        ParamSpec("handle", "Instagram @handle", "text", "boussaid.dali"),
        ParamSpec("urls_text", "Reel URLs (one per line, optional)", "textarea", ""),
        ParamSpec("top_n", "Top N Clips", "int", 10, min=1, max=50),
        ParamSpec("scan_limit", "Max Posts to Scan", "int", 25, min=1, max=100),
        ParamSpec("browser", "Cookie Browser", "choice", "none", choices=["none", "chrome", "edge", "firefox"]),
        ParamSpec("download_clips", "Download MP4s", "bool", True),
    ]

    def run(
        self,
        input_path: Path | None,
        params: dict[str, Any],
        ctx: ToolContext,
    ) -> ToolOutput:
        handle = clean_handle(params["handle"])
        urls_raw = params["urls_text"].strip()
        entries = parse_urls_text(urls_raw) if urls_raw else fetch_reels(handle, int(params["scan_limit"]))
        if not entries:
            raise EngineError(f"No Reels found for @{handle}.")

        selected = entries[: int(params["top_n"])]
        out_dir = ctx.out_root / handle
        downloaded: list[dict[str, Any]] = []
        if params["download_clips"]:
            downloaded = download_reels(selected, handle, out_dir, browser=params["browser"])

        payload = {
            "handle": handle,
            "out_dir": str(out_dir),
            "total_found": len(entries),
            "downloaded_count": len(downloaded),
            "clips": downloaded if downloaded else [{k: v for k, v in e.items() if k != "video_url"} for e in selected],
        }
        return ToolOutput(
            kind="json",
            mime="application/json",
            extension="json",
            data=json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"),
            metadata={"handle": handle, "downloaded_count": len(downloaded)},
        )
