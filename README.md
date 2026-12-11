# ig-cycle-poster

**The set-and-forget Instagram video cycler.**

Drop a folder of videos. Run the script once.  
It will keep posting them forever — one by one — with human-like timing, automatic Instagram-optimized re-encoding, and intelligent cycle tracking.

When it finishes the last video, it starts again from the first.

```bash
python post_videos.py
```

---

## Why this is different

Most Instagram tools are either heavy schedulers or fragile one-shot scripts.

**ig-cycle-poster** is built for a single clear use case:

> *“I have a library of videos. Just keep posting them in a loop, forever, without me thinking about it.”*

It prioritizes reliability, simplicity, and looking human.

---

## Features

| Feature | What it does |
|--------|--------------|
| **Endless Cycling** | Posts every video, then automatically restarts from the top |
| **Smart Progress** | Tracks which videos were posted in the *current cycle*. Survives restarts |
| **Auto Re-encoding** | Forces perfect 1080×1920 (9:16) H.264 + AAC via ffmpeg |
| **Human-like Delays** | Random interval (default 45–75 min) so it doesn’t look robotic |
| **Reels + Stories** | Post as Reel, Story, or both |
| **Caption Support** | Optional `.txt` file next to each video |
| **Duration Filter** | Skip videos that are too short or too long |
| **Session Persistence** | Reuses login to reduce Instagram challenges |
| **Dry-run Mode** | Test the whole flow without posting |
| **Pretty CLI** | Clean status panel + colored logs powered by Rich |
| **.env Config** | No more editing the Python file for credentials |

---

## Quick Start

### 1. Requirements

- Python 3.10+
- [ffmpeg](https://ffmpeg.org/) (must be in PATH)

```bash
# macOS
brew install ffmpeg

# Ubuntu / Debian
sudo apt update && sudo apt install ffmpeg
```

### 2. Install

```bash
git clone https://github.com/washington-oyekunle/ig-cycle-poster.git
cd ig-cycle-poster
pip install -r requirements.txt
```

### 3. Configure

```bash
cp .env.example .env
```

Edit `.env`:

```env
IG_USERNAME=your_instagram_username
IG_PASSWORD=your_instagram_password

POST_MODE=reel          # reel | story | both

MIN_DELAY_MINUTES=45
MAX_DELAY_MINUTES=75
```

### 4. Add videos

```bash
mkdir videos
# drop your .mp4 / .mov files here
```

Optional captions (same name + `.txt`):

```
videos/
├── clip01.mp4
├── clip01.txt      ← caption for this video
├── clip02.mp4
└── clip02.txt
```

### 5. Run

```bash
python post_videos.py
```

That’s it. Leave it running.

---

## Useful commands

```bash
# Normal endless run
python post_videos.py

# Test without actually posting
python post_videos.py --dry-run

# Check current progress
python post_videos.py --status
```

---

## How the cycling works

1. Scans the `videos/` folder.
2. Picks the next video that hasn’t been posted in the **current cycle**.
3. Re-encodes it to Instagram-friendly specs.
4. Posts it (Reel / Story / both).
5. Waits a random time.
6. When every valid video has been posted → clears progress and starts over.

Progress is saved in `progress.json`. You can stop and restart anytime.

---

## Configuration reference

| Variable | Default | Description |
|---------|---------|-------------|
| `IG_USERNAME` | — | Instagram username |
| `IG_PASSWORD` | — | Instagram password |
| `POST_MODE` | `reel` | `reel`, `story`, or `both` |
| `MIN_DELAY_MINUTES` | `45` | Minimum delay between posts |
| `MAX_DELAY_MINUTES` | `75` | Maximum delay between posts |
| `DEFAULT_CAPTION` | empty | Used when no `.txt` file exists |
| `KEEP_PROCESSED` | `false` | Keep re-encoded files after posting |
| `MIN_DURATION` | `3` | Skip videos shorter than this (seconds) |
| `MAX_DURATION` | `90` | Skip videos longer than this (`0` = no limit) |
| `VIDEOS_DIR` | `videos` | Folder containing your videos |

---

## Tips for staying under the radar

- Start with longer delays (2–3 hours) for the first few days.
- Never delete `session.json` — it reduces login challenges.
- Keep normal human activity on the account while the bot runs.
- Instagram can still challenge or restrict accounts. Use at your own risk.

---

## Disclaimer

This tool uses the unofficial Instagram private API (`instagrapi`).  
It is provided for educational and personal use only.  
Automating Instagram accounts carries a real risk of temporary or permanent restrictions. Use responsibly.

---

## License

MIT
