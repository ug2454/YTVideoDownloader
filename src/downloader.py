#!/usr/bin/env python3
"""Small YouTube video downloader CLI.

Uses yt-dlp and defaults to formats suitable for smaller offline files.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from typing import Any

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError


VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".flv", ".mpeg", ".mpg"}


def parse_js_runtimes(value: str) -> dict[str, dict[str, str]]:
    """Parse JS runtimes into yt-dlp API format: {runtime: {config}}."""
    runtimes: dict[str, dict[str, str]] = {}
    items = [item.strip() for item in value.split(",") if item.strip()]
    if not items:
        raise argparse.ArgumentTypeError(
            "Provide at least one runtime, e.g. node,deno."
        )

    for item in items:
        if ":" in item:
            runtime, path = item.split(":", 1)
            runtime = runtime.strip().lower()
            path = path.strip()
            if not runtime:
                raise argparse.ArgumentTypeError(
                    "Invalid js runtime entry. Expected runtime[:path]."
                )
            config: dict[str, str] = {}
            if path:
                config["path"] = path
            runtimes[runtime] = config
        else:
            runtimes[item.lower()] = {}

    return runtimes


def parse_filesize(value: str) -> int:
    """Parse human-friendly file sizes into bytes (e.g., 50M -> 52428800)."""
    raw = value.strip().upper()
    match = re.fullmatch(r"(\d+)([KMG]?)(B)?", raw)
    if not match:
        raise argparse.ArgumentTypeError(
            "Invalid size format. Use values like 20M, 50M, 100K, or bytes."
        )

    number = int(match.group(1))
    unit = match.group(2)
    factors = {
        "": 1,
        "K": 1024,
        "M": 1024 * 1024,
        "G": 1024 * 1024 * 1024,
    }

    size = number * factors[unit]
    if size <= 0:
        raise argparse.ArgumentTypeError("max filesize must be greater than 0.")
    return size


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download small YouTube videos for offline use.",
    )
    parser.add_argument(
        "url",
        help="YouTube URL (video, playlist item URL, or short URL).",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        default="downloads",
        help="Directory to save downloaded files (default: downloads).",
    )
    parser.add_argument(
        "--max-height",
        type=int,
        default=480,
        help="Maximum video height in pixels for smaller files (default: 480).",
    )
    parser.add_argument(
        "--max-filesize",
        type=parse_filesize,
        default=parse_filesize("50M"),
        help="Maximum filesize, e.g. 20M, 50M, 100M (default: 50M).",
    )
    parser.add_argument(
        "--audio-only",
        action="store_true",
        help="Download audio only as MP3.",
    )
    parser.add_argument(
        "--twitter-compatible",
        action=argparse.BooleanOptionalAction,
        default=True,
        help=(
            "Re-encode downloaded videos to Twitter/X-friendly MP4 "
            "(H.264 video + AAC audio). Use --no-twitter-compatible to disable."
        ),
    )
    parser.add_argument(
        "--js-runtimes",
        type=parse_js_runtimes,
        default=parse_js_runtimes("node,deno"),
        help=(
            "Comma-separated JS runtimes for YouTube extraction "
            "(runtime or runtime:path; default: node,deno)."
        ),
    )
    parser.add_argument(
        "--playlist",
        action="store_true",
        help="Allow playlist downloads when URL is a playlist.",
    )
    parser.add_argument(
        "--name-template",
        default="%(title).80s [%(id)s].%(ext)s",
        help="Output filename template using yt-dlp fields.",
    )
    return parser.parse_args()


def build_ydl_opts(args: argparse.Namespace) -> dict[str, Any]:
    outtmpl = os.path.join(args.output_dir, args.name_template)

    if args.audio_only:
        format_selector = "bestaudio/best"
        postprocessors: list[dict[str, Any]] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "128",
            }
        ]
        merge_output_format = None
    else:
        format_selector = (
            f"bestvideo[height<={args.max_height}]+bestaudio/"
            f"best[height<={args.max_height}]/best"
        )
        postprocessors = []
        merge_output_format = "mp4"

    opts: dict[str, Any] = {
        "format": format_selector,
        "outtmpl": outtmpl,
        "noplaylist": not args.playlist,
        "restrictfilenames": True,
        "max_filesize": args.max_filesize,
        "js_runtimes": args.js_runtimes,
        "quiet": False,
        "no_warnings": False,
        "continuedl": True,
        "ignoreerrors": False,
        "postprocessors": postprocessors,
    }

    if merge_output_format:
        opts["merge_output_format"] = merge_output_format

    return opts


def iter_downloaded_paths(info: Any) -> set[str]:
    paths: set[str] = set()
    if isinstance(info, dict):
        for key in ("filepath", "_filename"):
            value = info.get(key)
            if isinstance(value, str):
                paths.add(value)

        entries = info.get("entries")
        if isinstance(entries, list):
            for entry in entries:
                paths.update(iter_downloaded_paths(entry))

        requested = info.get("requested_downloads")
        if isinstance(requested, list):
            for item in requested:
                paths.update(iter_downloaded_paths(item))

    return paths


def is_video_file(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in VIDEO_EXTENSIONS


def convert_to_twitter_mp4(path: str) -> str:
    base, _ = os.path.splitext(path)
    output_path = f"{base}.mp4"
    temp_path = f"{base}.twitter_tmp.mp4"

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        path,
        "-map_metadata",
        "0",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-profile:v",
        "high",
        "-level",
        "4.1",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        temp_path,
    ]

    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except FileNotFoundError as err:
        raise RuntimeError(
            "ffmpeg is required for Twitter-compatible conversion but was not found on PATH."
        ) from err
    except subprocess.CalledProcessError as err:
        stderr = (err.stderr or "").strip().splitlines()
        detail = stderr[-1] if stderr else "Unknown ffmpeg error."
        raise RuntimeError(f"ffmpeg conversion failed: {detail}") from err

    os.replace(temp_path, output_path)
    if os.path.abspath(path) != os.path.abspath(output_path):
        os.remove(path)
    return output_path


def main() -> int:
    args = parse_args()
    os.makedirs(args.output_dir, exist_ok=True)

    ydl_opts = build_ydl_opts(args)

    try:
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(args.url, download=True)

        if args.twitter_compatible and not args.audio_only:
            converted_any = False
            for path in sorted(iter_downloaded_paths(info)):
                if os.path.isfile(path) and is_video_file(path):
                    new_path = convert_to_twitter_mp4(path)
                    print(f"Twitter-compatible MP4: {new_path}")
                    converted_any = True
            if not converted_any:
                print(
                    "No downloaded video files were found to convert for Twitter compatibility.",
                    file=sys.stderr,
                )
    except DownloadError as err:
        print(f"Download failed: {err}", file=sys.stderr)
        return 1
    except RuntimeError as err:
        print(f"Post-processing failed: {err}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Cancelled by user.", file=sys.stderr)
        return 130

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
