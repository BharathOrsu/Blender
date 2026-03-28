# 🎬 Live Story Animator

Turn any reference image into a **cinematic animated short film** — locally, in seconds.

---

## What it does

Live Story Animator takes a **reference image** + a **text prompt**, breaks the concept into a storyboard of scenes, applies **cinematic camera motion** (zoom, pan, shake), colour-grades the frames with a chosen **visual style**, overlays **scene labels**, and stitches everything into a final MP4 — with optional **crossfade transitions** between scenes.

---

## Features

| Feature | Description |
|---|---|
| 🎨 5 visual styles | Cinematic, Anime, Documentary, Comic, Dream |
| 🎥 6 camera motions | Zoom-in/out, Pan L/R, Shake, Static (per scene) |
| 📖 4 scene presets | Martial Arts, Hero Journey, Training Montage, Custom |
| 🎞️ Crossfade transitions | Smooth xfade between all clips |
| 🖼️ Thumbnails | Per-scene JPEG thumbnails auto-extracted |
| 📊 JSON output | story.json + storyboard.json per render |
| 🌐 Web UI | Full browser interface with live progress stream |
| 🔧 REST API | Headless job creation and polling |
| 🐳 Docker | One-command Docker setup |

---

## Quick Start

### Requirements
- Python 3.10+
- ffmpeg (system install)

### Install
```bash
pip install -r requirements.txt
```

### CLI Usage
```bash
# Basic render (martial arts preset, cinematic style)
python main.py \
  --prompt "Create a 20-second martial arts training animation" \
  --image assets/reference.png \
  --duration 20

# Anime style, hero journey preset, 1080p
python main.py \
  --prompt "Epic hero's journey" \
  --image assets/reference.png \
  --style anime \
  --preset hero_journey \
  --resolution 1920x1080 \
  --duration 24

# Custom scenes from a JSON file
python main.py \
  --prompt "Custom story" \
  --image assets/reference.png \
  --preset custom \
  --scenes my_scenes.json

# Render then open Web UI
python main.py --prompt "..." --image assets/reference.png --serve
```

### Web UI
```bash
python app.py
# Open http://localhost:7860
```

### Docker
```bash
docker build -t live_story_animator .
docker run --rm -v $(pwd)/output:/app/output live_story_animator

# With custom settings:
docker run --rm -v $(pwd)/output:/app/output live_story_animator \
  python main.py \
  --prompt "My custom story" \
  --image /app/assets/reference.png \
  --style anime \
  --duration 24
```

---

## Custom Scenes JSON Format

```json
[
  {
    "id": "s01",
    "label": "Opening",
    "action": "Detailed description of what happens in this scene.",
    "overlay": "Opening",
    "camera": "static"
  },
  {
    "id": "s02",
    "label": "Climax",
    "action": "The decisive moment.",
    "overlay": "Climax",
    "camera": "shake"
  }
]
```

**Camera values:** `zoom_in` | `zoom_out` | `pan_left` | `pan_right` | `shake` | `static`

---

## REST API

| Endpoint | Method | Description |
|---|---|---|
| `/api/create` | POST | Create a new animation job |
| `/api/status/<jid>` | GET | Get job status + result paths |
| `/api/progress/<jid>` | GET | SSE stream of live render log |
| `/api/jobs` | GET | List all jobs |
| `/api/download/<jid>/video` | GET | Download final MP4 |
| `/api/download/<jid>/story` | GET | Download story.json |
| `/api/delete/<jid>` | DELETE | Delete job & files |

---

## Output Structure

```
output/<job-id>/
├── final_animation.mp4   # Concatenated final video
├── story.json            # Full story specification
├── storyboard.json       # Scene-by-scene breakdown
├── clips/
│   ├── s01.mp4           # Individual scene clip
│   ├── s02.mp4
│   └── ...
└── thumbnails/
    ├── s01.jpg           # Scene thumbnail
    └── ...
```

---

## Architecture

```
main.py              CLI entry point (argparse + rich output)
app.py               Flask web server (SSE + REST API)
core/
  animator.py        Core render engine
    build_story()    → StorySpec from params
    render_animation() → full pipeline
    _build_clip()    → ffmpeg zoompan + style filter + overlay
    _concat_clips()  → ffmpeg xfade concat
templates/
  index.html         Studio UI (drag & drop, scene editor)
  job.html           Job progress & result viewer
static/
  uploads/           Uploaded reference images
  output/<jid>/      Per-job rendered output
```

---

## Credits

Built with FFmpeg, Flask, and Python.  
Reference image © respective owner.
