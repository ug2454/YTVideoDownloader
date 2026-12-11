# YouTube Small Video Downloader

Simple CLI downloader for saving small YouTube videos for offline use.

## Requirements

- Python 3.9+
- `ffmpeg` installed and available on your PATH (needed for format merge/audio conversion)

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

Basic download (small default settings):

```bash
python3 main.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

This defaults to:
- max resolution: `480p`
- max file size: `50M`
- output directory: `downloads/`

Examples:

```bash
# Smaller size cap
python3 main.py "https://youtu.be/VIDEO_ID" --max-filesize 20M

# Higher quality (still capped)
python3 main.py "https://youtu.be/VIDEO_ID" --max-height 720 --max-filesize 80M

# Disable Twitter-compatible conversion
python3 main.py "https://youtu.be/VIDEO_ID" --no-twitter-compatible

# Audio only
python3 main.py "https://youtu.be/VIDEO_ID" --audio-only

# Custom output folder
python3 main.py "https://youtu.be/VIDEO_ID" -o offline_videos

# Explicit JS runtime binary path (if needed)
python3 main.py "https://youtu.be/VIDEO_ID" --js-runtimes "node:/opt/homebrew/bin/node,deno"
```

## Options

```text
python3 main.py URL [--max-height N] [--max-filesize SIZE] [--audio-only]
                    [--twitter-compatible | --no-twitter-compatible]
                    [--playlist] [--js-runtimes LIST]
                    [-o OUTPUT_DIR] [--name-template TEMPLATE]
```

## Notes

- Download only content you own or have permission to save.
- Some videos may fail due to regional, age, or rights restrictions.
- If yt-dlp warns about JavaScript runtime, install Node.js and keep
  `--js-runtimes node,deno` (default).
- By default, video downloads are converted to a Twitter/X-friendly MP4
  (H.264 video + AAC audio + faststart).
