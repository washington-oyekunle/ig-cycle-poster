# ig-cycle-poster

**The set-and-forget Instagram video cycler.**

Drop your videos in a folder. Run the script once.  
It will keep posting them forever — one by one — with human-like timing, automatic Instagram-optimized re-encoding, and intelligent cycle tracking.

When it finishes the last video, it automatically starts again from the first.

---

## Why this exists

Most Instagram auto-posters are either:
- Overly complex schedulers, or
- Fragile one-shot scripts that die after a few posts

**ig-cycle-poster** is designed for a different use case:

> "I have a library of videos. Just keep posting them in a loop, forever, without me thinking about it."

It focuses on reliability, simplicity, and looking human.

---

## Features

| Feature | Description |
|--------|-------------|
| **Endless Cycling** | Posts every video, then automatically restarts from the top |
| **Smart Progress** | Remembers what was already posted in the current cycle. Survives restarts |
| **Auto Re-encoding** | Uses ffmpeg to force perfect 1080×1920 (9:16) H.264 + AAC for maximum Instagram compatibility |
| **Human-like Delays** | Random interval between 45–75 minutes (fully configurable) |
| **Reels + Stories** | Post as Reel, Story, or both |
| **Caption Support** | Optional `.txt` files next to each video |
| **Session Persistence** | Reuses login session to reduce Instagram challenges |
| **Clean Logging** | Logs to both console and `poster.log` |

---

## Quick Start

### 1. Requirements

- Python 3.10+
- [ffmpeg](https://ffmpeg.org/) installed and available in PATH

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

Open `post_videos.py` and edit the top section:

```python
IG_USERNAME = "your_instagram_username"
IG_PASSWORD = "your_instagram_password"

POST_MODE = "reel"          # "reel", "story", or "both"

MIN_DELAY = 45 * 60         # 45 minutes
MAX_DELAY = 75 * 60         # 75 minutes
```

### 4. Add your videos

```bash
mkdir videos
# put your .mp4 or .mov files inside
```

Optional: create a matching `.txt` file for captions:

```
videos/
├── video1.mp4
├── video1.txt      ← caption for video1
├── video2.mp4
└── video2.txt
```

### 5. Run

```bash
python post_videos.py
```

Leave it running. That’s it.

---

## How the cycling works

1. The script scans the `videos/` folder.
2. It posts the next video that hasn’t been posted in the **current cycle**.
3. After a successful post, it waits a random time (45–75 min by default).
4. When every video has been posted once → it clears the progress and starts the cycle again.

Progress is saved in `progress.json`, so you can stop and restart the script anytime without losing your place.

---

## Configuration Options

| Variable | Default | Meaning |
|---------|---------|--------|
| `POST_MODE` | `"reel"` | `"reel"`, `"story"`, or `"both"` |
| `MIN_DELAY` | `45 * 60` | Minimum seconds between posts |
| `MAX_DELAY` | `75 * 60` | Maximum seconds between posts |
| `DEFAULT_CAPTION` | `""` | Used when no `.txt` file exists |

---

## Tips for longevity

- Start with longer delays (2–3 hours) for the first few days.
- Don’t delete `session.json` — it reduces login challenges.
- Keep your account warm (normal activity) while the bot runs.
- Instagram can still challenge or restrict accounts. Use at your own risk.

---

## Disclaimer

This tool uses the unofficial Instagram private API via `instagrapi`.  
It is provided for educational and personal use.  
Automating Instagram accounts carries a risk of temporary or permanent restrictions. Use responsibly and at your own risk.

---

## License

MIT
