"""
engine/pipeline.py — The Full Animation Pipeline

This orchestrates every stage:
  1. Agent plans the animation from the prompt
  2. Inbetweener generates every frame's pose
  3. Renderer draws each frame
  4. VFX engine composites effects on each frame
  5. FFmpeg assembles all PNGs → final MP4

Progress is reported via a callback so the web UI can stream live updates.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from PIL import Image

from agent.planner import AnimationPlan, AnimationPlanner
from core.poses import ALL_POSES
from engine.inbetweener import build_full_frame_sequence
from engine.renderer import FrameRenderer, CANVAS_W, CANVAS_H
from vfx.effects import apply_vfx


def _run_ffmpeg(cmd: str, cb: Optional[Callable] = None) -> None:
    if cb:
        cb(f"[FFMPEG] {cmd[:100]}…")
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed:\n{result.stderr[-500:]}")
    if cb:
        cb("[FFMPEG] Done ✓")


def run_pipeline(
    prompt: str,
    output_dir: Path,
    style: str = "anime",
    fps: int = 24,
    canvas_w: int = CANVAS_W,
    canvas_h: int = CANVAS_H,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Dict:
    """
    Full pipeline: prompt → MP4.
    Returns a results dict with paths to all outputs.
    """

    def log(msg: str):
        if progress_cb:
            progress_cb(msg)

    output_dir = Path(output_dir)
    frames_dir = output_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    # ── STAGE 1: Agent Planning ───────────────────────────────────────────
    log("[STAGE 1/5] Agent is planning the animation…")
    planner = AnimationPlanner()
    plan = planner.plan(prompt=prompt, style=style, fps=fps)

    log(f"[AGENT] Title: {plan.title}")
    log(f"[AGENT] Style: {plan.style} | FPS: {plan.fps}")
    log(f"[AGENT] Beats planned: {len(plan.beats)}")
    for i, beat in enumerate(plan.beats):
        log(f"[AGENT]   Beat {i+1}: {beat.label} ({beat.action_name}) VFX={beat.vfx}")

    # Save plan JSON
    plan_path = output_dir / "animation_plan.json"
    plan_dict = {
        "title":            plan.title,
        "prompt":           plan.prompt,
        "style":            plan.style,
        "fps":              plan.fps,
        "background_color": plan.background_color,
        "character_color":  plan.character_color,
        "agent_reasoning":  plan.agent_reasoning,
        "beats": [
            {
                "action":      b.action_name,
                "label":       b.label,
                "vfx":         b.vfx,
                "speed":       b.speed_multiplier,
                "description": b.description,
            }
            for b in plan.beats
        ],
    }
    plan_path.write_text(json.dumps(plan_dict, indent=2))
    log(f"[AGENT] Plan saved → {plan_path.name}")

    # ── STAGE 2: Inbetweening ─────────────────────────────────────────────
    log("[STAGE 2/5] Inbetweener generating frame sequence…")
    frame_sequence = build_full_frame_sequence(plan.beats, fps=fps)
    total_frames = len(frame_sequence)
    total_sec = total_frames / fps
    log(f"[INBETWEEN] {total_frames} frames generated ({total_sec:.1f}s at {fps}fps)")

    # ── STAGE 3: Rendering frames ─────────────────────────────────────────
    log("[STAGE 3/5] Rendering frames (drawing every frame from scratch)…")
    frame_renderer = FrameRenderer(
        style=plan.style,
        bg_hex=plan.background_color,
        char_hex=plan.character_color,
        scale=1.0,
    )

    # Build per-beat info for VFX timing
    beat_start_frames: List[int] = []
    beat_end_frames:   List[int] = []
    current = 0
    for beat in plan.beats:
        beat_start_frames.append(current)
        frames_for_beat = sum(
            1 for _, act, _, bidx in frame_sequence if bidx == plan.beats.index(beat)
        )
        # Fallback: count from sequence
        beat_end_frames.append(current)
        current += 1

    # Recompute properly
    beat_frame_counts: Dict[int, int] = {}
    for _, _, _, bidx in frame_sequence:
        beat_frame_counts[bidx] = beat_frame_counts.get(bidx, 0) + 1

    beat_starts: Dict[int, int] = {}
    acc = 0
    for bidx in sorted(beat_frame_counts):
        beat_starts[bidx] = acc
        acc += beat_frame_counts[bidx]

    frame_paths = []
    prev_frame_img: Optional[Image.Image] = None

    for frame_idx, (pose, action_name, label, beat_idx) in enumerate(frame_sequence):
        # Render character frame
        img = frame_renderer.render(
            pose=pose,
            frame_num=frame_idx,
            label=label,
            facing=1,
            canvas_w=canvas_w,
            canvas_h=canvas_h,
        )

        # ── STAGE 4 (inline): Apply VFX ───────────────────────────────────
        beat = plan.beats[beat_idx]
        if beat.vfx:
            beat_start    = beat_starts.get(beat_idx, 0)
            frame_in_beat = frame_idx - beat_start
            beat_total    = beat_frame_counts.get(beat_idx, 1)

            # Get joint positions for VFX targeting
            joints = frame_renderer.rig.compute_joints(pose)

            img = apply_vfx(
                img=img,
                vfx_tags=beat.vfx,
                joints=joints,
                action_name=action_name,
                frame_within_beat=frame_in_beat,
                beat_total_frames=beat_total,
                style=plan.style,
                prev_frame=prev_frame_img,
                intensity=beat.speed_multiplier,
            )

        # Save frame
        frame_path = frames_dir / f"frame_{frame_idx:05d}.png"
        img.save(str(frame_path), "PNG", optimize=False)
        frame_paths.append(frame_path)

        prev_frame_img = img

        # Progress update every 10 frames
        if frame_idx % 10 == 0 or frame_idx == total_frames - 1:
            pct = int((frame_idx + 1) / total_frames * 100)
            log(f"[RENDER] Frame {frame_idx+1}/{total_frames} ({pct}%) — {label}")

    log(f"[RENDER] All {total_frames} frames drawn ✓")

    # ── STAGE 5: FFmpeg assembly ──────────────────────────────────────────
    log("[STAGE 5/5] FFmpeg assembling frames → MP4…")
    output_video = output_dir / "animation.mp4"

    ffmpeg_cmd = (
        f"ffmpeg -y "
        f"-framerate {fps} "
        f"-i {shlex.quote(str(frames_dir / 'frame_%05d.png'))} "
        f"-c:v libx264 "
        f"-preset medium "
        f"-crf 18 "
        f"-pix_fmt yuv420p "
        f"-movflags +faststart "
        f"{shlex.quote(str(output_video))}"
    )
    _run_ffmpeg(ffmpeg_cmd, cb=log)

    # Probe final video
    probe_cmd = (
        f"ffprobe -v error -show_entries format=duration,size,bit_rate "
        f"-show_entries stream=width,height,r_frame_rate "
        f"-of json {shlex.quote(str(output_video))}"
    )
    probe_result = subprocess.run(probe_cmd, shell=True, capture_output=True, text=True)
    try:
        probe_data = json.loads(probe_result.stdout)
    except Exception:
        probe_data = {}

    # Extract thumbnails (one per beat)
    thumbnails = []
    for beat_idx, beat in enumerate(plan.beats):
        beat_start = beat_starts.get(beat_idx, 0)
        mid_frame  = beat_start + beat_frame_counts.get(beat_idx, 1) // 2
        mid_frame  = min(mid_frame, total_frames - 1)

        thumb_path = output_dir / f"thumb_{beat_idx:02d}.jpg"
        if mid_frame < len(frame_paths):
            src_img = Image.open(frame_paths[mid_frame])
            src_img.thumbnail((320, 240))
            src_img.save(str(thumb_path), "JPEG", quality=85)
            thumbnails.append(str(thumb_path))

    log(f"\n✅ Animation complete!")
    log(f"   Video:  {output_video}")
    log(f"   Frames: {total_frames} drawn from scratch")
    log(f"   Duration: {total_sec:.1f}s")

    return {
        "video":        str(output_video),
        "plan_json":    str(plan_path),
        "frames_dir":   str(frames_dir),
        "total_frames": total_frames,
        "duration_sec": total_sec,
        "fps":          fps,
        "thumbnails":   thumbnails,
        "plan":         plan_dict,
        "probe":        probe_data,
    }
