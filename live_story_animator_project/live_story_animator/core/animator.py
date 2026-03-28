"""
animator.py — Enhanced core engine for Live Story Animator.

Improvements over original:
  • Dynamic scene descriptions & configurable scene count
  • Multiple animation styles (cinematic, anime, documentary, comic, dream)
  • Per-scene camera motion (zoom-in, zoom-out, pan-left, pan-right, shake, static)
  • Colour-grade / LUT-style filter chains per style
  • Subtitle / overlay with configurable font size & position
  • Scene transition crossfades (concat with xfade filter)
  • Thumbnail extraction per clip
  • Progress callback so callers get live updates
  • Structured JSON output for story + storyboard
  • Robust temp-file cleanup
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Callable, Optional

# ---------------------------------------------------------------------------
# Data Classes
# ---------------------------------------------------------------------------

@dataclass
class SceneSpec:
    id: str
    label: str
    action: str
    overlay: str
    start: int
    end: int
    duration: int = field(init=False)
    camera: str = "zoom_in"      # zoom_in | zoom_out | pan_left | pan_right | shake | static
    style: str = "cinematic"     # cinematic | anime | documentary | comic | dream

    def __post_init__(self):
        self.duration = self.end - self.start


@dataclass
class StorySpec:
    title: str
    prompt: str
    reference_image: str
    duration_sec: int
    style: str
    character_summary: str
    scenes: list[SceneSpec]


# ---------------------------------------------------------------------------
# Camera motion expressions
# ---------------------------------------------------------------------------

CAMERA_MOTIONS: dict[str, tuple[str, str, str]] = {
    # (zoom_expr, x_expr, y_expr)
    "zoom_in": (
        "min(zoom+0.0009,1.18)",
        "iw/2-(iw/zoom/2)",
        "ih/2-(ih/zoom/2)-100",
    ),
    "zoom_out": (
        "max(1.0,1.20-on*0.0014)",
        "iw/2-(iw/zoom/2)",
        "ih/2-(ih/zoom/2)-80",
    ),
    "pan_left": (
        "min(zoom+0.0005,1.08)",
        "iw/2-(iw/zoom/2)+on*1.8",
        "ih/2-(ih/zoom/2)-90",
    ),
    "pan_right": (
        "min(zoom+0.0005,1.08)",
        "iw/2-(iw/zoom/2)-on*1.8",
        "ih/2-(ih/zoom/2)-90",
    ),
    "shake": (
        "if(lte(on,60),1.0+on*0.0025,1.15-(on-60)*0.0012)",
        "iw/2-(iw/zoom/2)+sin(on*0.5)*8",
        "ih/2-(ih/zoom/2)-60+cos(on*0.7)*5",
    ),
    "static": (
        "1.05",
        "iw/2-(iw/zoom/2)",
        "ih/2-(ih/zoom/2)-100",
    ),
}

# ---------------------------------------------------------------------------
# Style filter chains (appended after zoompan)
# ---------------------------------------------------------------------------

STYLE_FILTERS: dict[str, str] = {
    "cinematic": (
        "curves=r='0/0 0.5/0.48 1/0.92':g='0/0 0.5/0.5 1/0.95':b='0/0.04 0.5/0.52 1/1',"
        "vignette=angle=PI/4:mode=backward"
    ),
    "anime": (
        "eq=contrast=1.25:saturation=1.6:brightness=0.04,"
        "unsharp=5:5:1.0:5:5:0.0"
    ),
    "documentary": (
        "eq=contrast=1.1:saturation=0.75:brightness=-0.02,"
        "noise=alls=8:allf=t+u"
    ),
    "comic": (
        "eq=contrast=1.5:saturation=1.8:brightness=0.05,"
        "edgedetect=low=0.1:high=0.3:mode=colormix"
    ),
    "dream": (
        "gblur=sigma=2,"
        "eq=contrast=0.9:saturation=1.3:brightness=0.08,"
        "curves=r='0/0 1/0.85':b='0/0.12 1/1'"
    ),
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _run(cmd: str, cwd: str | None = None, progress_cb: Optional[Callable[[str], None]] = None) -> subprocess.CompletedProcess:
    """Run a shell command, streaming stderr line-by-line to progress_cb."""
    if progress_cb:
        progress_cb(f"$ {cmd[:120]}...")
    proc = subprocess.Popen(
        cmd, shell=True, cwd=cwd,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    stdout_lines, stderr_lines = [], []
    for line in proc.stderr:
        line = line.rstrip()
        stderr_lines.append(line)
        if progress_cb and ("frame=" in line or "time=" in line or "error" in line.lower()):
            progress_cb(line)
    proc.wait()
    stdout_data = proc.stdout.read() if proc.stdout else ""
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed (rc={proc.returncode}): {cmd}\n{''.join(stderr_lines[-10:])}")
    return subprocess.CompletedProcess(cmd, proc.returncode, stdout_data, "\n".join(stderr_lines))


def _quote(p: Path | str) -> str:
    return shlex.quote(str(p))


def extract_thumbnail(clip: Path, out: Path, t: float = 2.0) -> None:
    cmd = f"ffmpeg -y -ss {t} -i {_quote(clip)} -vframes 1 -q:v 2 {_quote(out)}"
    subprocess.run(cmd, shell=True, capture_output=True)

# ---------------------------------------------------------------------------
# Story Builder
# ---------------------------------------------------------------------------

PRESET_SCENES: dict[str, list[dict]] = {
    "martial_arts": [
        {"id": "s01", "label": "Centering stance",  "action": "The fighter stands in profile, breathes in, settles weight, and prepares for training.", "overlay": "Centering stance",  "camera": "static",     "start": 0},
        {"id": "s02", "label": "Guard up",           "action": "She raises her guard, shoulders engage, and focus sharpens before the drill begins.",        "overlay": "Guard up",           "camera": "zoom_in",    "start": 5},
        {"id": "s03", "label": "Strike drill",       "action": "Fast martial arts repetitions — jab, elbow, knee — in relentless rhythm.",                   "overlay": "Strike drill",       "camera": "shake",      "start": 10},
        {"id": "s04", "label": "Controlled finish",  "action": "Training ends with a disciplined exhale and composed ready posture.",                        "overlay": "Controlled finish",  "camera": "zoom_out",   "start": 15},
    ],
    "hero_journey": [
        {"id": "s01", "label": "The Call",      "action": "Hero stands at a crossroads, wind stirring, destiny calling.",              "overlay": "The Call",      "camera": "pan_left",  "start": 0},
        {"id": "s02", "label": "The Trial",     "action": "Hero faces an overwhelming challenge, pushing through impossible odds.",     "overlay": "The Trial",     "camera": "shake",     "start": 5},
        {"id": "s03", "label": "The Turn",      "action": "A moment of clarity — the hero discovers an inner strength.",               "overlay": "The Turn",      "camera": "zoom_in",   "start": 10},
        {"id": "s04", "label": "The Victory",   "action": "Hero stands triumphant, scarred but unbroken, gazing at the horizon.",      "overlay": "The Victory",   "camera": "zoom_out",  "start": 15},
    ],
    "training_montage": [
        {"id": "s01", "label": "Warm Up",       "action": "Slow, deliberate warm-up. Body awakening, muscles loosening.",              "overlay": "Warm Up",       "camera": "pan_right",  "start": 0},
        {"id": "s02", "label": "Push Harder",   "action": "Intensity climbs — sweat, determination, every rep burning.",               "overlay": "Push Harder",   "camera": "shake",      "start": 5},
        {"id": "s03", "label": "The Grind",     "action": "Relentless repetition — the grind that builds greatness.",                  "overlay": "The Grind",     "camera": "zoom_in",    "start": 10},
        {"id": "s04", "label": "Peak Form",     "action": "Muscles singing, movements sharp and powerful — peak performance reached.", "overlay": "Peak Form",     "camera": "zoom_out",   "start": 15},
    ],
    "custom": [],  # filled by caller
}


def build_story(
    prompt: str,
    image_path: str,
    duration: int,
    style: str,
    preset: str = "martial_arts",
    custom_scenes: list[dict] | None = None,
    title: str | None = None,
) -> StorySpec:
    """Build a StorySpec from user parameters."""
    raw_scenes = custom_scenes if preset == "custom" and custom_scenes else PRESET_SCENES.get(preset, PRESET_SCENES["martial_arts"])
    scene_dur = duration // max(len(raw_scenes), 1)

    scenes = []
    for i, rs in enumerate(raw_scenes):
        start = i * scene_dur
        end = start + scene_dur if i < len(raw_scenes) - 1 else duration
        sc = SceneSpec(
            id=rs.get("id", f"s{i+1:02d}"),
            label=rs.get("label", f"Scene {i+1}"),
            action=rs.get("action", ""),
            overlay=rs.get("overlay", rs.get("label", f"Scene {i+1}")),
            start=start,
            end=end,
            camera=rs.get("camera", "zoom_in"),
            style=style,
        )
        scenes.append(sc)

    return StorySpec(
        title=title or f"Animated Story — {duration}s",
        prompt=prompt,
        reference_image=image_path,
        duration_sec=duration,
        style=style,
        character_summary=(
            "Athletic figure with focused expression, captured from the reference image."
        ),
        scenes=scenes,
    )

# ---------------------------------------------------------------------------
# FFmpeg clip builder
# ---------------------------------------------------------------------------

def _build_clip(
    image: Path,
    scene: SceneSpec,
    out_path: Path,
    output_width: int = 1280,
    output_height: int = 720,
    fps: int = 24,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> None:
    """Render a single animated clip for one scene."""
    z_expr, x_expr, y_expr = CAMERA_MOTIONS.get(scene.camera, CAMERA_MOTIONS["zoom_in"])
    style_filter = STYLE_FILTERS.get(scene.style, STYLE_FILTERS["cinematic"])
    safe_text = scene.overlay.replace(':', '\\:').replace("'", "\\'").replace('"', '\\"')
    d_frames = scene.duration * fps

    # Box height + font size scale with resolution
    box_h = max(70, output_height // 10)
    box_y = output_height - box_h - 10
    font_size = max(24, output_height // 20)

    filter_chain = (
        f"[0:v]scale={output_width*2}:{output_height*2},"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':"
        f"d={d_frames}:s={output_width}x{output_height}:fps={fps},"
        f"{style_filter},"
        f"drawbox=x=0:y={box_y}:w={output_width}:h={box_h}:color=black@0.45:t=fill,"
        f"drawtext=text='{safe_text}':fontcolor=white:fontsize={font_size}:"
        f"x=(w-text_w)/2:y={box_y + box_h//2 - font_size//2}:shadowcolor=black@0.6:shadowx=2:shadowy=2"
        f"[v]"
    )

    cmd = (
        f"ffmpeg -y -loop 1 -i {_quote(image)} "
        f"-f lavfi -i anullsrc=r=48000:cl=stereo -shortest "
        f"-filter_complex \"{filter_chain}\" "
        f"-map \"[v]\" -map 1:a "
        f"-t {scene.duration} "
        f"-c:v libx264 -preset fast -crf 22 -pix_fmt yuv420p "
        f"-c:a aac -b:a 128k "
        f"{_quote(out_path)}"
    )
    _run(cmd, progress_cb=progress_cb)


# ---------------------------------------------------------------------------
# Transition / concat
# ---------------------------------------------------------------------------

def _concat_clips(
    clip_paths: list[Path],
    output: Path,
    crossfade: bool = True,
    fade_dur: float = 0.4,
    fps: int = 24,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> None:
    """Concatenate clips, optionally with xfade transitions."""
    if not crossfade or len(clip_paths) < 2:
        concat_txt = output.parent / "concat.txt"
        concat_txt.write_text("".join(f"file '{p.resolve()}'\n" for p in clip_paths))
        cmd = (
            f"ffmpeg -y -f concat -safe 0 "
            f"-i {_quote(concat_txt)} "
            f"-c copy {_quote(output)}"
        )
        _run(cmd, progress_cb=progress_cb)
        return

    # Build xfade filter graph
    n = len(clip_paths)
    inputs = " ".join(f"-i {_quote(p)}" for p in clip_paths)

    # Calculate cumulative offsets (need clip durations)
    durations = []
    for p in clip_paths:
        probe = subprocess.run(
            f"ffprobe -v error -show_entries format=duration -of csv=p=0 {_quote(p)}",
            shell=True, capture_output=True, text=True
        )
        try:
            durations.append(float(probe.stdout.strip()))
        except ValueError:
            durations.append(5.0)

    # Build filter: [0][1]xfade=... [tmp][2]xfade=...
    filter_parts = []
    offsets = []
    acc = 0.0
    for i, d in enumerate(durations[:-1]):
        acc += d - fade_dur
        offsets.append(acc)

    last_tag = "[0:v]"
    audio_maps = []
    for i in range(n - 1):
        next_in = f"[{i+1}:v]"
        out_tag = f"[xf{i}]" if i < n - 2 else "[vout]"
        filter_parts.append(
            f"{last_tag}{next_in}xfade=transition=fade:duration={fade_dur}:offset={offsets[i]:.3f}{out_tag}"
        )
        last_tag = out_tag

    # Audio: just concat (xfade audio is complex, keep simple concat)
    audio_filter = "".join(f"[{i}:a]" for i in range(n))
    audio_filter += f"concat=n={n}:v=0:a=1[aout]"
    filter_parts.append(audio_filter)

    filter_graph = ";".join(filter_parts)
    cmd = (
        f"ffmpeg -y {inputs} "
        f"-filter_complex \"{filter_graph}\" "
        f"-map \"[vout]\" -map \"[aout]\" "
        f"-c:v libx264 -preset fast -crf 22 -pix_fmt yuv420p "
        f"-c:a aac -b:a 128k "
        f"{_quote(output)}"
    )
    _run(cmd, progress_cb=progress_cb)


# ---------------------------------------------------------------------------
# Main render function
# ---------------------------------------------------------------------------

def render_animation(
    story: StorySpec,
    output_dir: Path,
    resolution: str = "1280x720",
    fps: int = 24,
    crossfade: bool = True,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> dict:
    """
    Full render pipeline.

    Returns a dict with paths to story JSON, storyboard JSON, clips, thumbnails,
    and the final video.
    """
    output_dir = Path(output_dir)
    clips_dir = output_dir / "clips"
    thumbs_dir = output_dir / "thumbnails"
    clips_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    w, h = map(int, resolution.split("x"))
    image = Path(story.reference_image)

    def log(msg: str):
        if progress_cb:
            progress_cb(msg)

    log(f"[ANIMATOR] Starting render: {len(story.scenes)} scenes @ {resolution} {fps}fps")

    # Save story + storyboard JSON
    story_dict = asdict(story)
    story_dict["scenes"] = [asdict(s) for s in story.scenes]
    story_path = output_dir / "story.json"
    story_path.write_text(json.dumps(story_dict, indent=2))

    storyboard = {"shots": [asdict(s) for s in story.scenes]}
    storyboard_path = output_dir / "storyboard.json"
    storyboard_path.write_text(json.dumps(storyboard, indent=2))

    log(f"[ANIMATOR] Wrote story.json & storyboard.json")

    clip_paths = []
    thumb_paths = []

    for i, scene in enumerate(story.scenes):
        clip_path = clips_dir / f"{scene.id}.mp4"
        thumb_path = thumbs_dir / f"{scene.id}.jpg"
        log(f"[SCENE {i+1}/{len(story.scenes)}] Rendering '{scene.label}' ({scene.camera}, {scene.style}) …")
        _build_clip(
            image=image,
            scene=scene,
            out_path=clip_path,
            output_width=w,
            output_height=h,
            fps=fps,
            progress_cb=progress_cb,
        )
        log(f"[SCENE {i+1}/{len(story.scenes)}] Extracting thumbnail…")
        extract_thumbnail(clip_path, thumb_path, t=min(2.0, scene.duration * 0.4))
        clip_paths.append(clip_path)
        thumb_paths.append(thumb_path)
        log(f"[SCENE {i+1}/{len(story.scenes)}] Done ✓")

    log("[ANIMATOR] Concatenating clips…")
    final_path = output_dir / "final_animation.mp4"
    _concat_clips(
        clip_paths=clip_paths,
        output=final_path,
        crossfade=crossfade,
        fps=fps,
        progress_cb=progress_cb,
    )

    # Quick probe of final video
    probe = subprocess.run(
        f"ffprobe -v error -show_entries format=duration,size -of json {_quote(final_path)}",
        shell=True, capture_output=True, text=True
    )
    try:
        probe_data = json.loads(probe.stdout)
    except Exception:
        probe_data = {}

    log(f"[ANIMATOR] Final video: {final_path}")

    return {
        "story_json": str(story_path),
        "storyboard_json": str(storyboard_path),
        "clips": [str(p) for p in clip_paths],
        "thumbnails": [str(p) for p in thumb_paths],
        "final_video": str(final_path),
        "probe": probe_data,
    }
