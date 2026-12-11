#!/usr/bin/env python3
"""
ig-cycle-poster
Smart looping Instagram video poster.

Features:
- Automatic ffmpeg re-encoding to Instagram-friendly 1080x1920 (9:16)
- Human-like random delays (45-75 min by default)
- Intelligent cycle tracking (skips already-posted videos, restarts only after full cycle)
- Support for Reels, Stories, or both
- Persistent progress across restarts
- Session reuse to reduce login challenges
"""

import json
import time
import random
import logging
import subprocess
import shutil
from pathlib import Path
from instagrapi import Client
from instagrapi.exceptions import LoginRequired, ClientError

# ================== CONFIG ==================
IG_USERNAME = "your_instagram_username"
IG_PASSWORD = "your_instagram_password"

VIDEOS_DIR = Path("videos")
PROCESSED_DIR = Path("processed")          # temporary re-encoded files
SESSION_FILE = Path("session.json")
PROGRESS_FILE = Path("progress.json")

# Posting mode: "reel", "story", or "both"
POST_MODE = "reel"

# Delay range in seconds (45–75 minutes by default)
MIN_DELAY = 45 * 60
MAX_DELAY = 75 * 60

DEFAULT_CAPTION = ""
# ============================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("poster.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

PROCESSED_DIR.mkdir(exist_ok=True)


def check_ffmpeg():
    if shutil.which("ffmpeg") is None:
        raise RuntimeError(
            "ffmpeg not found. Please install ffmpeg and make sure it is available in your PATH.\n"
            "  macOS: brew install ffmpeg\n"
            "  Ubuntu/Debian: sudo apt install ffmpeg\n"
            "  Windows: download from https://ffmpeg.org/download.html"
        )


def get_video_list() -> list[Path]:
    """Return sorted list of video files"""
    videos = sorted(
        list(VIDEOS_DIR.glob("*.mp4")) + list(VIDEOS_DIR.glob("*.mov"))
    )
    return videos


def get_caption(video_path: Path) -> str:
    """Load caption from matching .txt file, otherwise use default"""
    txt_path = video_path.with_suffix(".txt")
    if txt_path.exists():
        return txt_path.read_text(encoding="utf-8").strip()
    return DEFAULT_CAPTION


def load_progress() -> set[str]:
    if PROGRESS_FILE.exists():
        data = json.loads(PROGRESS_FILE.read_text())
        return set(data.get("posted", []))
    return set()


def save_progress(posted: set[str]):
    PROGRESS_FILE.write_text(json.dumps({"posted": list(posted)}, indent=2))


def reencode_for_instagram(input_path: Path) -> Path:
    """
    Re-encode any video to Instagram-friendly format:
    - Exactly 1080x1920 (9:16) with smart padding
    - H.264 High profile + yuv420p
    - AAC 128k audio
    - Faststart for quick playback
    """
    output_path = PROCESSED_DIR / f"{input_path.stem}_ig.mp4"

    # Scale + pad to 1080x1920 while preserving aspect ratio
    vf = (
        "scale=1080:1920:force_original_aspect_ratio=decrease,"
        "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
        "setsar=1,format=yuv420p"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", str(input_path),
        "-vf", vf,
        "-c:v", "libx264",
        "-profile:v", "high",
        "-preset", "medium",
        "-b:v", "10M",
        "-maxrate", "14M",
        "-bufsize", "20M",
        "-g", "60",
        "-c:a", "aac",
        "-b:a", "128k",
        "-ar", "48000",
        "-movflags", "+faststart",
        str(output_path)
    ]

    logger.info(f"Re-encoding {input_path.name} → Instagram format...")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        logger.error(f"ffmpeg failed:\n{result.stderr}")
        raise RuntimeError(f"Failed to re-encode {input_path.name}")

    logger.info(f"Re-encoded successfully: {output_path.name}")
    return output_path


def login() -> Client:
    cl = Client()
    if SESSION_FILE.exists():
        try:
            cl.load_settings(SESSION_FILE)
            cl.get_timeline_feed()  # validate session
            logger.info("Loaded existing session")
            return cl
        except Exception:
            logger.warning("Session invalid or expired, logging in again...")

    cl.login(IG_USERNAME, IG_PASSWORD)
    cl.dump_settings(SESSION_FILE)
    logger.info("Logged in and saved new session")
    return cl


def post_video(cl: Client, video_path: Path, caption: str) -> bool:
    try:
        # Always re-encode for maximum compatibility
        ig_path = reencode_for_instagram(video_path)

        success = False

        if POST_MODE in ("reel", "both"):
            logger.info(f"Uploading as Reel: {video_path.name}")
            media = cl.clip_upload(ig_path, caption=caption)
            logger.info(f"Reel posted → https://www.instagram.com/p/{media.code}/")
            success = True

        if POST_MODE in ("story", "both"):
            logger.info(f"Uploading as Story: {video_path.name}")
            cl.video_upload_to_story(ig_path, caption=caption)
            logger.info("Story posted successfully")
            success = True

        # Clean up temporary re-encoded file
        try:
            ig_path.unlink(missing_ok=True)
        except Exception:
            pass

        return success

    except Exception as e:
        logger.error(f"Failed to post {video_path.name}: {e}")
        return False


def main():
    check_ffmpeg()

    if not VIDEOS_DIR.exists():
        logger.error(f"Videos folder not found: {VIDEOS_DIR.resolve()}")
        logger.info("Create a 'videos' folder and put your .mp4 / .mov files inside.")
        return

    cl = login()
    videos = get_video_list()

    if not videos:
        logger.error("No video files found in the videos folder")
        return

    logger.info(f"Found {len(videos)} videos | Mode: {POST_MODE}")
    logger.info("Starting continuous cycling poster...")

    posted = load_progress()

    while True:
        # Find the next video that has not been posted in the current cycle
        next_video = None
        for video in videos:
            if video.name not in posted:
                next_video = video
                break

        # Full cycle completed → reset and start over
        if next_video is None:
            logger.info("✅ Full cycle completed. Starting over from the top.")
            posted.clear()
            save_progress(posted)
            continue

        caption = get_caption(next_video)
        success = post_video(cl, next_video, caption)

        if success:
            posted.add(next_video.name)
            save_progress(posted)
            logger.info(f"Progress: {len(posted)}/{len(videos)} in current cycle")

        # Human-like random delay
        delay = random.randint(MIN_DELAY, MAX_DELAY)
        minutes = delay // 60
        logger.info(f"Next post in approximately {minutes} minutes...")
        time.sleep(delay)


if __name__ == "__main__":
    main()
