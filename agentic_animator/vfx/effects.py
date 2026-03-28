"""
vfx/effects.py — Visual Effects Engine

All effects are drawn programmatically on PIL Images.
No external assets needed — pure geometry and math.

Effects:
  • Speed lines         — radial lines from character center (fast movement)
  • Impact flash        — bright circular burst at strike point
  • Motion blur         — directional blur on the character
  • Dust puff           — particle cloud at foot impact
  • Sweat drops         — flying droplets (intense effort)
  • Focus lines         — dramatic convergence lines (tension moment)
  • Afterimage          — faded ghost of previous pose (anime speed)
  • Shockwave           — expanding ring at impact point
  • Vignette            — darkened edges (cinematic)
  • Film grain          — subtle noise (gritty style)
  • Screen flash        — full-frame white flash (knockout)
  • Action panel lines  — comic-book panel borders
"""

from __future__ import annotations

import math
import random
from typing import Tuple, Optional, List

from PIL import Image, ImageDraw, ImageFilter
import numpy as np


# ── Speed Lines ────────────────────────────────────────────────────────────

def draw_speed_lines(
    img: Image.Image,
    origin: Tuple[float, float],
    count: int = 24,
    intensity: float = 1.0,
    direction_angle: float = 0.0,   # degrees, 0 = to the right
    spread: float = 60.0,           # degrees spread either side of direction
    color: Tuple[int, int, int, int] = (255, 255, 255, 160),
    style: str = "anime",
) -> Image.Image:
    """Draw radial speed lines from origin point."""
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    w, h = img.size
    max_len = math.hypot(w, h) * 0.7 * intensity

    random.seed(42)  # deterministic per-frame
    for i in range(count):
        # Angle within spread cone
        angle_off = random.uniform(-spread / 2, spread / 2)
        angle = math.radians(direction_angle + angle_off)

        # Start point: near origin with small jitter
        sx = origin[0] + random.uniform(-8, 8)
        sy = origin[1] + random.uniform(-8, 8)

        # Line length varies
        line_len = random.uniform(max_len * 0.4, max_len)
        ex = sx + math.cos(angle) * line_len
        ey = sy - math.sin(angle) * line_len

        # Width: thicker near origin, thinner at tip
        lw = random.randint(1, 3) if style == "anime" else 1
        alpha_val = random.randint(80, 200)
        line_color = (*color[:3], alpha_val)

        draw.line([(sx, sy), (ex, ey)], fill=line_color, width=lw)

    img = img.convert("RGBA")
    img = Image.alpha_composite(img, overlay)
    return img.convert("RGB")


# ── Impact Flash ───────────────────────────────────────────────────────────

def draw_impact_flash(
    img: Image.Image,
    center: Tuple[float, float],
    radius: float = 60.0,
    intensity: float = 1.0,
    style: str = "anime",
    color: Tuple[int, int, int] = (255, 240, 80),
) -> Image.Image:
    """Draw a starburst impact effect at the strike point."""
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    cx, cy = center
    r = radius * intensity

    # Outer glow circle
    glow_alpha = 100
    draw.ellipse([cx - r * 1.4, cy - r * 1.4, cx + r * 1.4, cy + r * 1.4],
                 fill=(*color, glow_alpha))

    # Main burst circle
    draw.ellipse([cx - r, cy - r, cx + r, cy + r],
                 fill=(*color, 180))

    # Starburst spikes
    spike_count = 12 if style in ("anime", "comic") else 8
    for i in range(spike_count):
        angle = math.radians(i * 360 / spike_count)
        # Long and short alternating spikes
        spike_r = r * (2.2 if i % 2 == 0 else 1.4)
        ex = cx + math.cos(angle) * spike_r
        ey = cy - math.sin(angle) * spike_r
        # Spike width
        w_angle = angle + math.pi / 2
        ww = r * 0.18
        p1 = (cx + math.cos(w_angle) * ww, cy - math.sin(w_angle) * ww)
        p2 = (cx - math.cos(w_angle) * ww, cy + math.sin(w_angle) * ww)
        draw.polygon([p1, (ex, ey), p2], fill=(*color, 200))

    # Inner bright core
    inner_r = r * 0.35
    draw.ellipse([cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r],
                 fill=(255, 255, 255, 230))

    img = img.convert("RGBA")
    img = Image.alpha_composite(img, overlay)
    return img.convert("RGB")


# ── Motion Blur ────────────────────────────────────────────────────────────

def draw_motion_blur(
    img: Image.Image,
    direction: float = 0.0,     # degrees
    strength: int = 8,
    intensity: float = 1.0,
) -> Image.Image:
    """Apply directional motion blur to simulate fast movement."""
    import numpy as np

    strength = max(1, int(strength * intensity))
    arr = np.array(img, dtype=np.float32)

    angle_rad = math.radians(direction)
    dx = math.cos(angle_rad)
    dy = -math.sin(angle_rad)

    result = np.zeros_like(arr, dtype=np.float32)
    weight_sum = 0.0

    for i in range(strength):
        t = i / strength
        weight = 1.0 - t * 0.7   # fade out
        ox = int(dx * i * 2)
        oy = int(dy * i * 2)
        shifted = np.roll(arr, (oy, ox), axis=(0, 1))
        result += shifted * weight
        weight_sum += weight

    if weight_sum > 0:
        result /= weight_sum

    blurred = Image.fromarray(np.clip(result, 0, 255).astype(np.uint8))

    # Blend with original
    blend_alpha = min(0.75, 0.3 * intensity)
    return Image.blend(img, blurred, blend_alpha)


# ── Dust Puff ──────────────────────────────────────────────────────────────

def draw_dust_puff(
    img: Image.Image,
    center: Tuple[float, float],
    frame_within_vfx: int = 0,
    intensity: float = 1.0,
    color: Tuple[int, int, int] = (180, 160, 120),
) -> Image.Image:
    """Draw expanding dust cloud at foot impact point."""
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    cx, cy = center
    random.seed(frame_within_vfx * 7)

    # Particles expand over time
    expand = (frame_within_vfx + 1) * 12 * intensity
    alpha_decay = max(20, 160 - frame_within_vfx * 25)

    for i in range(10):
        angle = random.uniform(0, 2 * math.pi)
        dist = random.uniform(0, expand)
        r = random.uniform(4, 16) * intensity
        px = cx + math.cos(angle) * dist
        py = cy - math.sin(angle) * dist * 0.4  # flatten ellipse
        alpha = int(alpha_decay * random.uniform(0.5, 1.0))
        draw.ellipse([px - r, py - r * 0.6, px + r, py + r * 0.6],
                     fill=(*color, alpha))

    img = img.convert("RGBA")
    img = Image.alpha_composite(img, overlay)
    return img.convert("RGB")


# ── Focus Lines ────────────────────────────────────────────────────────────

def draw_focus_lines(
    img: Image.Image,
    center: Tuple[float, float],
    count: int = 40,
    intensity: float = 1.0,
    color: Tuple[int, int, int] = (255, 255, 255),
) -> Image.Image:
    """Dramatic convergence lines pointing toward focus center."""
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    w, h = img.size
    cx, cy = center
    max_r = math.hypot(w, h)

    random.seed(99)
    for i in range(count):
        angle = random.uniform(0, 2 * math.pi)
        start_r = max_r * random.uniform(0.6, 1.0)
        sx = cx + math.cos(angle) * start_r
        sy = cy + math.sin(angle) * start_r

        # Point toward center
        near_r = random.uniform(20, 60) * intensity
        ex = cx + math.cos(angle) * near_r
        ey = cy + math.sin(angle) * near_r

        alpha = random.randint(60, 140)
        lw = random.randint(1, 3)
        draw.line([(sx, sy), (ex, ey)], fill=(*color, alpha), width=lw)

    img = img.convert("RGBA")
    img = Image.alpha_composite(img, overlay)
    return img.convert("RGB")


# ── Afterimage ─────────────────────────────────────────────────────────────

def draw_afterimage(
    img: Image.Image,
    prev_frame: Image.Image,
    alpha: float = 0.30,
    tint: Tuple[int, int, int] = (100, 120, 255),
) -> Image.Image:
    """Composite a tinted ghost of the previous frame (anime speed effect)."""
    if prev_frame is None:
        return img

    ghost = prev_frame.copy().convert("RGBA")
    # Tint the ghost
    ghost_arr = np.array(ghost, dtype=np.float32)
    for c, tv in enumerate(tint):
        ghost_arr[:, :, c] = ghost_arr[:, :, c] * 0.3 + tv * 0.7
    ghost_arr[:, :, 3] = ghost_arr[:, :, 3] * alpha
    ghost_img = Image.fromarray(np.clip(ghost_arr, 0, 255).astype(np.uint8))

    base = img.convert("RGBA")
    img_out = Image.alpha_composite(base, ghost_img)
    return img_out.convert("RGB")


# ── Shockwave ──────────────────────────────────────────────────────────────

def draw_shockwave(
    img: Image.Image,
    center: Tuple[float, float],
    frame_within_vfx: int = 0,
    intensity: float = 1.0,
    color: Tuple[int, int, int] = (255, 255, 255),
) -> Image.Image:
    """Expanding ring shockwave effect."""
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    cx, cy = center
    base_r = (frame_within_vfx + 1) * 25 * intensity
    alpha = max(10, 200 - frame_within_vfx * 45)

    # Draw multiple expanding rings
    for ring in range(3):
        r = base_r - ring * 12
        if r < 5:
            continue
        ring_alpha = int(alpha * (1 - ring * 0.28))
        lw = max(1, 5 - ring * 2)
        draw.ellipse(
            [cx - r, cy - r * 0.6, cx + r, cy + r * 0.6],
            outline=(*color, ring_alpha),
            width=lw,
        )

    img = img.convert("RGBA")
    img = Image.alpha_composite(img, overlay)
    return img.convert("RGB")


# ── Vignette ───────────────────────────────────────────────────────────────

def draw_vignette(
    img: Image.Image,
    strength: float = 0.5,
) -> Image.Image:
    """Darken edges for cinematic feel."""
    w, h = img.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    cx, cy = w / 2, h / 2
    max_r = math.hypot(cx, cy)

    for step in range(20):
        t = step / 20
        r_x = cx * (0.5 + t * 0.6)
        r_y = cy * (0.5 + t * 0.6)
        alpha = int(strength * 255 * (t ** 2) * 0.4)
        draw.ellipse([cx - r_x, cy - r_y, cx + r_x, cy + r_y],
                     outline=(0, 0, 0, alpha), width=3)

    img = img.convert("RGBA")
    img = Image.alpha_composite(img, overlay)
    return img.convert("RGB")


# ── Screen Flash ───────────────────────────────────────────────────────────

def draw_screen_flash(
    img: Image.Image,
    intensity: float = 0.6,
    color: Tuple[int, int, int] = (255, 255, 255),
) -> Image.Image:
    """Momentary full-screen white flash at peak impact."""
    flash = Image.new("RGB", img.size, color)
    return Image.blend(img, flash, intensity)


# ── Film Grain ─────────────────────────────────────────────────────────────

def draw_film_grain(
    img: Image.Image,
    strength: float = 0.06,
    seed: int = 0,
) -> Image.Image:
    """Add subtle film grain noise."""
    arr = np.array(img, dtype=np.float32)
    rng = np.random.RandomState(seed)
    noise = rng.normal(0, strength * 255, arr.shape).astype(np.float32)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(arr)


# ── Action Panel Lines (comic style) ──────────────────────────────────────

def draw_panel_lines(
    img: Image.Image,
    style: str = "comic",
) -> Image.Image:
    """Add comic-book panel border."""
    if style != "comic":
        return img
    draw = ImageDraw.Draw(img)
    w, h = img.size
    border = 6
    draw.rectangle([border, border, w - border, h - border],
                   outline=(10, 10, 10), width=border)
    return img


# ── Main VFX Compositor ────────────────────────────────────────────────────

def apply_vfx(
    img: Image.Image,
    vfx_tags: List[str],
    joints: dict,
    action_name: str,
    frame_within_beat: int,
    beat_total_frames: int,
    style: str = "anime",
    prev_frame: Optional[Image.Image] = None,
    intensity: float = 1.0,
) -> Image.Image:
    """
    Apply all VFX for a frame based on the vfx_tags list.
    This is called by the pipeline for every frame that has VFX.
    """
    # Derive key positions from joints
    root       = joints.get("root",      (400, 430))
    l_hand     = joints.get("l_hand",    (450, 350))
    r_hand     = joints.get("r_hand",    (350, 350))
    l_foot     = joints.get("l_foot",    (380, 520))
    r_foot     = joints.get("r_foot",    (420, 520))
    chest      = joints.get("chest",     (400, 360))

    # Determine which "hand" is striking based on action
    if "cross" in action_name or "elbow" in action_name or "uppercut" in action_name:
        strike_point = r_hand
    elif "kick" in action_name or "knee" in action_name:
        strike_point = r_foot
    else:
        strike_point = l_hand

    # When does the peak/impact happen in this beat?
    impact_frame = int(beat_total_frames * 0.55)
    is_impact_frame = abs(frame_within_beat - impact_frame) <= 2
    is_near_impact  = abs(frame_within_beat - impact_frame) <= 5

    # ── Apply each VFX tag ────────────────────────────────────────────────
    from agent.planner import (
        VFX_SPEED_LINES, VFX_IMPACT_FLASH, VFX_MOTION_BLUR,
        VFX_DUST_PUFF, VFX_SWEAT_DROPS, VFX_FOCUS_LINES,
        VFX_AFTERIMAGE, VFX_SHOCKWAVE,
    )

    # Speed lines — appear on wind-up and fast movement frames
    if VFX_SPEED_LINES in vfx_tags and is_near_impact:
        direction = 0.0  # toward right (attacker facing right)
        if "kick" in action_name:
            direction = 30.0
        img = draw_speed_lines(
            img,
            origin=chest,
            count=20,
            intensity=intensity,
            direction_angle=direction,
            spread=50,
            style=style,
        )

    # Motion blur — on fast frames
    if VFX_MOTION_BLUR in vfx_tags and is_near_impact:
        blur_dir = 0.0
        if "kick" in action_name:
            blur_dir = 45.0
        img = draw_motion_blur(img, direction=blur_dir, strength=6, intensity=intensity * 0.8)

    # Afterimage — 2-3 frames before impact on combos
    if VFX_AFTERIMAGE in vfx_tags and prev_frame is not None and is_near_impact:
        img = draw_afterimage(img, prev_frame, alpha=0.25)

    # Impact flash — right at impact frame
    if VFX_IMPACT_FLASH in vfx_tags and is_impact_frame:
        img = draw_impact_flash(img, center=strike_point, radius=55, intensity=intensity, style=style)
        # Momentary screen flash
        img = draw_screen_flash(img, intensity=0.25)

    # Shockwave — expands over several frames around impact
    if VFX_SHOCKWAVE in vfx_tags and is_near_impact:
        frame_offset = frame_within_beat - (impact_frame - 2)
        if 0 <= frame_offset <= 5:
            img = draw_shockwave(img, center=strike_point,
                                 frame_within_vfx=frame_offset, intensity=intensity)

    # Dust puff — on kick/knee ground impact
    if VFX_DUST_PUFF in vfx_tags and is_near_impact:
        frame_offset = max(0, frame_within_beat - impact_frame + 1)
        foot_ground = (root[0], 520)
        img = draw_dust_puff(img, center=foot_ground, frame_within_vfx=frame_offset, intensity=intensity)

    # Focus lines — on block/defensive poses
    if VFX_FOCUS_LINES in vfx_tags:
        img = draw_focus_lines(img, center=chest, count=30, intensity=intensity * 0.6)

    # Always: vignette for dramatic framing
    img = draw_vignette(img, strength=0.4)

    # Comic panel border
    if style == "comic":
        img = draw_panel_lines(img, style=style)

    return img
