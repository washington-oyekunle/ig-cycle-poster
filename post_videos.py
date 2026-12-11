#!/usr/bin/env python3
"""
ig-cycle-poster
================
A smart, zero-maintenance Instagram video cycler.

Drop videos in a folder → run once → it posts forever with human-like timing,
automatic Instagram-optimized re-encoding, and intelligent cycle tracking.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import random
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.table import Table

from instagrapi import Client
from instagrapi.exceptions import ClientError, LoginRequired

# ---------------------------------------------------------------------------
# Logging setup (pretty console + file)
# ---------------------------------------------------------------------------
console = Console()
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    datefmt="[%X]",
    handlers=[
        RichHandler(console=console, rich_tracebacks=True, show_path=False),
        logging.FileHandler("poster.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("ig-cycle-poster")


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
@dataclass
class Config:
    username: str
    password: str
    post_mode: str = "reel"  # reel | story | both
    min_delay: int = 45 * 60
    max_delay: int = 75 * 60
    videos_dir: Path = Path("videos")
    processed_dir: Path = Path("processed")
    session_file: Path = Path("session.json")
    progress_file: Path = Path("progress.json")
    default_caption: str = ""
    keep_processed: bool = False
    min_duration: int = 3
    max_duration: int = 90  # 0 = no limit
    dry_run: bool = False

    @classmethod
    def from_env(cls, dry_run: bool = False) -> "Config":
        load_dotenv()

        def get_int(key: str, default: int) -> int:
            val = os.getenv(key)
            return int(val) if val is not None else default

        def get_bool(key: str, default: bool) -> bool:
            val = os.getenv(key)
            if val is None:
                return default
            return val.lower() in ("1", "true", "yes", "on")

        username = os.getenv("IG_USERNAME", "").strip()
        password = os.getenv("IG_PASSWORD", "").strip()

        if not username or not password:
            console.print(
                "[bold red]Missing credentials.[/] "
                "Set IG_USERNAME and IG_PASSWORD in a .env file or environment."
            )
            sys.exit(1)

        post_mode = os.getenv("POST_MODE", "reel").lower().strip()
        if post_mode not in ("reel", "story", "both"):
            console.print(f"[bold red]Invalid POST_MODE:[/] {post_mode}")
            sys.exit(1)

        min_minutes = get_int("MIN_DELAY_MINUTES", 45)
        max_minutes = get_int("MAX_DELAY_MINUTES", 75)

        return cls(
            username=username,
            password=password,
            post_mode=post_mode,
            min_delay=min_minutes * 60,
            max_delay=max_minutes * 60,
            videos_dir=Path(os.getenv("VIDEOS_DIR", "videos")),
            processed_dir=Path(os.getenv("PROCESSED_DIR", "processed")),
            session_file=Path(os.getenv("SESSION_FILE", "session.json")),
            progress_file=Path(os.getenv("PROGRESS_FILE", "progress.json")),
            default_caption=os.getenv("DEFAULT_CAPTION", ""),
            keep_processed=get_bool("KEEP_PROCESSED", False),
            min_duration=get_int("MIN_DURATION", 3),
            max_duration=get_int("MAX_DURATION", 90),
            dry_run=dry_run,
        )


# ---------------------------------------------------------------------------
# Core Poster
# ---------------------------------------------------------------------------
class CyclePoster:
    def __init__(self, config: Config):
        self.cfg = config
        self.cfg.processed_dir.mkdir(exist_ok=True)
        self.client: Optional[Client] = None

    # ---- helpers ----------------------------------------------------------
    def check_ffmpeg(self) -> None:
        if shutil.which("ffmpeg") is None:
            raise RuntimeError(
                "ffmpeg not found.\n"
                "  macOS:        brew install ffmpeg\n"
                "  Ubuntu/Debian: sudo apt install ffmpeg\n"
                "  Windows:     https://ffmpeg.org/download.html"
            )

    def get_videos(self) -> list[Path]:
        if not self.cfg.videos_dir.exists():
            self.cfg.videos_dir.mkdir(parents=True, exist_ok=True)
            logger.warning(f"Created empty videos folder: {self.cfg.videos_dir}")
            return []

        videos = sorted(
            list(self.cfg.videos_dir.glob("*.mp4"))
            + list(self.cfg.videos_dir.glob("*.mov"))
            + list(self.cfg.videos_dir.glob("*.MP4"))
            + list(self.cfg.videos_dir.glob("*.MOV"))
        )
        return videos

    def get_caption(self, video: Path) -> str:
        txt = video.with_suffix(".txt")
        if txt.exists():
            return txt.read_text(encoding="utf-8").strip()
        return self.cfg.default_caption

    def load_progress(self) -> set[str]:
        if self.cfg.progress_file.exists():
            try:
                data = json.loads(self.cfg.progress_file.read_text(encoding="utf-8"))
                return set(data.get("posted", []))
            except Exception:
                return set()
        return set()

    def save_progress(self, posted: set[str]) -> None:
        self.cfg.progress_file.write_text(
            json.dumps({"posted": sorted(posted)}, indent=2),
            encoding="utf-8",
        )

    def get_duration(self, path: Path) -> float:
        """Return video duration in seconds using ffprobe."""
        try:
            cmd = [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            return float(result.stdout.strip())
        except Exception:
            return 0.0

    def is_valid_duration(self, path: Path) -> bool:
        duration = self.get_duration(path)
        if duration <= 0:
            return True  # can't determine, allow

        if duration < self.cfg.min_duration:
            logger.warning(
                f"Skipping {path.name}: too short ({duration:.1f}s < {self.cfg.min_duration}s)"
            )
            return False

        if self.cfg.max_duration > 0 and duration > self.cfg.max_duration:
            logger.warning(
                f"Skipping {path.name}: too long ({duration:.1f}s > {self.cfg.max_duration}s)"
            )
            return False

        return True

    # ---- re-encoding ------------------------------------------------------
    def reencode(self, input_path: Path) -> Path:
        output_path = self.cfg.processed_dir / f"{input_path.stem}_ig.mp4"

        vf = (
            "scale=1080:1920:force_original_aspect_ratio=decrease,"
            "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
            "setsar=1,format=yuv420p"
        )

        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(input_path),
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-profile:v",
            "high",
            "-preset",
            "medium",
            "-b:v",
            "10M",
            "-maxrate",
            "14M",
            "-bufsize",
            "20M",
            "-g",
            "60",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            str(output_path),
        ]

        logger.info(f"Re-encoding [cyan]{input_path.name}[/] → Instagram format...")
        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            logger.error(result.stderr[-1500:] if result.stderr else "Unknown ffmpeg error")
            raise RuntimeError(f"ffmpeg failed for {input_path.name}")

        return output_path

    # ---- Instagram client -------------------------------------------------
    def login(self) -> Client:
        cl = Client()

        if self.cfg.session_file.exists():
            try:
                cl.load_settings(self.cfg.session_file)
                cl.get_timeline_feed()
                logger.info("Session loaded successfully")
                return cl
            except Exception:
                logger.warning("Session invalid or expired — logging in again")

        cl.login(self.cfg.username, self.cfg.password)
        cl.dump_settings(self.cfg.session_file)
        logger.info("Logged in and saved new session")
        return cl

    def post(self, video: Path, caption: str) -> bool:
        if self.cfg.dry_run:
            logger.info(f"[DRY-RUN] Would post: {video.name}")
            return True

        ig_path = None
        try:
            ig_path = self.reencode(video)
            success = False

            if self.cfg.post_mode in ("reel", "both"):
                logger.info(f"Uploading as [bold green]Reel[/]: {video.name}")
                media = self.client.clip_upload(ig_path, caption=caption)
                logger.info(f"Reel live → https://www.instagram.com/p/{media.code}/")
                success = True

            if self.cfg.post_mode in ("story", "both"):
                logger.info(f"Uploading as [bold magenta]Story[/]: {video.name}")
                self.client.video_upload_to_story(ig_path, caption=caption)
                logger.info("Story posted")
                success = True

            return success

        except Exception as e:
            logger.error(f"Failed to post {video.name}: {e}")
            return False

        finally:
            if ig_path and not self.cfg.keep_processed:
                try:
                    ig_path.unlink(missing_ok=True)
                except Exception:
                    pass

    # ---- main loop --------------------------------------------------------
    def run(self) -> None:
        self.check_ffmpeg()
        self.client = self.login()

        videos = self.get_videos()
        if not videos:
            logger.error("No videos found. Put .mp4 / .mov files in the videos/ folder.")
            return

        # Pretty status
        table = Table(title="ig-cycle-poster", show_header=False, box=None)
        table.add_row("Videos found", str(len(videos)))
        table.add_row("Post mode", self.cfg.post_mode)
        table.add_row(
            "Delay range",
            f"{self.cfg.min_delay // 60}–{self.cfg.max_delay // 60} min",
        )
        table.add_row("Dry run", str(self.cfg.dry_run))
        console.print(Panel(table, border_style="blue"))

        posted = self.load_progress()
        logger.info(f"Resuming cycle — {len(posted)}/{len(videos)} already posted")

        while True:
            # Refresh video list in case user added new files
            videos = self.get_videos()
            if not videos:
                logger.warning("No videos left. Waiting 10 minutes...")
                time.sleep(600)
                continue

            next_video = None
            for v in videos:
                if v.name not in posted and self.is_valid_duration(v):
                    next_video = v
                    break

            # Full cycle completed
            if next_video is None:
                # Check if we only have invalid videos left
                valid_left = [v for v in videos if self.is_valid_duration(v)]
                if not valid_left:
                    logger.error("No valid-duration videos remaining. Exiting.")
                    return

                logger.info("[bold green]✅ Full cycle complete.[/] Restarting from the top.")
                posted.clear()
                self.save_progress(posted)
                continue

            caption = self.get_caption(next_video)
            success = self.post(next_video, caption)

            if success:
                posted.add(next_video.name)
                self.save_progress(posted)
                logger.info(
                    f"Progress: [bold]{len(posted)}/{len(videos)}[/] in current cycle"
                )

            # Human-like random delay
            delay = random.randint(self.cfg.min_delay, self.cfg.max_delay)
            minutes = delay // 60
            seconds = delay % 60
            logger.info(f"Next post in approximately [cyan]{minutes}m {seconds}s[/]")
            time.sleep(delay)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="ig-cycle-poster — endless Instagram video cycler",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python post_videos.py              # normal run
  python post_videos.py --dry-run    # test without posting
  python post_videos.py --status     # show current progress
        """,
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate posting without actually uploading",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Show current progress and exit",
    )
    args = parser.parse_args()

    config = Config.from_env(dry_run=args.dry_run)
    poster = CyclePoster(config)

    if args.status:
        videos = poster.get_videos()
        posted = poster.load_progress()
        console.print(
            Panel(
                f"[bold]Videos:[/] {len(videos)}\n"
                f"[bold]Posted this cycle:[/] {len(posted)}\n"
                f"[bold]Remaining:[/] {len(videos) - len(posted)}",
                title="Status",
                border_style="green",
            )
        )
        return

    try:
        poster.run()
    except KeyboardInterrupt:
        console.print("\n[yellow]Stopped by user.[/]")
    except Exception as e:
        logger.exception(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
