"""
engine/renderer.py — Frame-by-Frame Character Renderer

This is the drawing engine. For every frame, it:
1. Takes the computed joint positions from the rig
2. Draws EVERY body part as geometric shapes (no photos, no AI images)
3. Applies the visual style (anime / comic / sketch / realistic)
4. Saves the frame as a PNG

Drawing pipeline per frame:
  background → shadow → back limbs → torso → front limbs → head → face → style overlay

All drawing uses PIL (Pillow) — pure Python geometry.
This is exactly how a 2D game character or animated series is rendered.
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from core.rig import CharacterRig, Pose, DRAW_ORDER, BONE_LENGTHS


# ── Canvas settings ───────────────────────────────────────────────────────
CANVAS_W = 800
CANVAS_H = 720


# ── Style colour palettes ─────────────────────────────────────────────────
STYLE_PALETTES = {
    "anime": {
        "outline":      (20,  20,  40),
        "skin":         (255, 218, 185),
        "skin_shadow":  (220, 170, 130),
        "hair":         (30,  20,  60),
        "outfit_main":  (44,  62, 122),
        "outfit_dark":  (28,  40,  90),
        "outfit_light": (80, 100, 180),
        "joint_dot":    (255, 255, 255),
        "outline_width": 4,
        "limb_width":    14,
        "draw_cel":      True,
    },
    "comic": {
        "outline":      (10,  10,  10),
        "skin":         (255, 204, 153),
        "skin_shadow":  (200, 150, 100),
        "hair":         (30,  20,  10),
        "outfit_main":  (139,  0,   0),
        "outfit_dark":  (100,  0,   0),
        "outfit_light": (200, 60,  60),
        "joint_dot":    (255, 255,   0),
        "outline_width": 5,
        "limb_width":    16,
        "draw_cel":      True,
    },
    "sketch": {
        "outline":      (40,  35,  30),
        "skin":         (230, 210, 190),
        "skin_shadow":  (180, 160, 140),
        "hair":         (60,  50,  40),
        "outfit_main":  (80,  80,  80),
        "outfit_dark":  (50,  50,  50),
        "outfit_light": (130, 130, 130),
        "joint_dot":    (40,  35,  30),
        "outline_width": 3,
        "limb_width":    12,
        "draw_cel":      False,
    },
    "realistic": {
        "outline":      (15,  15,  20),
        "skin":         (210, 165, 130),
        "skin_shadow":  (160, 115,  85),
        "hair":         (20,  15,  10),
        "outfit_main":  (35,  45,  55),
        "outfit_dark":  (20,  28,  38),
        "outfit_light": (60,  75,  90),
        "joint_dot":    (200, 200, 200),
        "outline_width": 3,
        "limb_width":    13,
        "draw_cel":      False,
    },
}

# Background colours per style
STYLE_BG = {
    "anime":     [(13,  13,  26),  (20,  20,  45)],   # gradient top/bottom
    "comic":     [(250, 240, 220), (230, 215, 190)],
    "sketch":    [(245, 240, 232), (230, 222, 210)],
    "realistic": [(10,  15,  30),  (5,   10,  20)],
}


def _hex_to_rgb(h: str) -> Tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def _blend(c1: Tuple, c2: Tuple, t: float) -> Tuple:
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def _cap_line(draw: ImageDraw.ImageDraw, x0, y0, x1, y1, width: int, fill, outline, outline_w: int):
    """Draw a capsule (rounded rectangle) between two points."""
    dx = x1 - x0
    dy = y1 - y0
    length = math.hypot(dx, dy)
    if length < 1:
        return
    # Perpendicular unit vector
    px = -dy / length * (width / 2)
    py =  dx / length * (width / 2)

    poly = [
        (x0 + px, y0 + py),
        (x1 + px, y1 + py),
        (x1 - px, y1 - py),
        (x0 - px, y0 - py),
    ]

    if outline_w > 0:
        ow = outline_w / 2
        opoly = [
            (x0 + px * (1 + ow / (width / 2)), y0 + py * (1 + ow / (width / 2))),
            (x1 + px * (1 + ow / (width / 2)), y1 + py * (1 + ow / (width / 2))),
            (x1 - px * (1 + ow / (width / 2)), y1 - py * (1 + ow / (width / 2))),
            (x0 - px * (1 + ow / (width / 2)), y0 - py * (1 + ow / (width / 2))),
        ]
        draw.polygon(opoly, fill=outline)

    draw.polygon(poly, fill=fill)

    # End caps (circles)
    r = width // 2
    if outline_w > 0:
        draw.ellipse([x0 - r - outline_w, y0 - r - outline_w,
                      x0 + r + outline_w, y0 + r + outline_w], fill=outline)
        draw.ellipse([x1 - r - outline_w, y1 - r - outline_w,
                      x1 + r + outline_w, y1 + r + outline_w], fill=outline)
    draw.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=fill)
    draw.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=fill)


def _gradient_bg(img: Image.Image, top_color: Tuple, bottom_color: Tuple):
    """Fill image with a vertical gradient."""
    w, h = img.size
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        color = _blend(top_color, bottom_color, t)
        draw.line([(0, y), (w, y)], fill=color)


class CharacterRenderer:
    """
    Draws the character on a PIL Image for a given frame.
    Works with any CharacterRig + Pose.
    """

    def __init__(self, style: str = "anime", bg_hex: str = "#0d0d1a", char_hex: str = "#2c3e7a"):
        self.style = style
        self.palette = STYLE_PALETTES.get(style, STYLE_PALETTES["anime"])
        self.bg_color_top, self.bg_color_bot = STYLE_BG.get(style, STYLE_BG["anime"])

        # Override outfit colour from planner
        rc = _hex_to_rgb(char_hex)
        self.palette = dict(self.palette)
        self.palette["outfit_main"]  = rc
        self.palette["outfit_dark"]  = tuple(max(0, c - 40) for c in rc)
        self.palette["outfit_light"] = tuple(min(255, c + 50) for c in rc)

    def render_frame(
        self,
        joints: Dict[str, Tuple[float, float]],
        frame_num: int,
        label: str = "",
        facing: int = 1,          # 1 = facing right, -1 = facing left
        canvas_w: int = CANVAS_W,
        canvas_h: int = CANVAS_H,
    ) -> Image.Image:
        img = Image.new("RGB", (canvas_w, canvas_h), self.bg_color_top)
        _gradient_bg(img, self.bg_color_top, self.bg_color_bot)
        draw = ImageDraw.Draw(img, "RGBA")

        p = self.palette
        ow = p["outline_width"]
        lw = p["limb_width"]
        skin      = p["skin"]
        skin_s    = p["skin_shadow"]
        outfit    = p["outfit_main"]
        outfit_d  = p["outfit_dark"]
        outfit_l  = p["outfit_light"]
        outline   = p["outline"]
        hair      = p["hair"]

        # Helper: get joint coords (with fallback)
        def J(name, fallback=(400, 400)):
            return joints.get(name, fallback)

        root     = J("root")
        spine    = J("spine")
        chest    = J("chest")
        neck     = J("neck")
        head_tip = J("head")

        # ── 1. Floor shadow ───────────────────────────────────────────────
        sx, sy = root[0], canvas_h - 40
        shadow_w = 60
        shadow_h = 14
        draw.ellipse([sx - shadow_w, sy - shadow_h, sx + shadow_w, sy + shadow_h],
                     fill=(0, 0, 0, 80))

        # ── 2. BACK limbs (drawn first, appear behind body) ───────────────
        # Right thigh + shin + foot
        r_thigh = J("r_thigh"); r_shin = J("r_shin"); r_foot = J("r_foot")
        _cap_line(draw, *root, *r_thigh,  lw - 2, outfit_d,  outline, ow)
        _cap_line(draw, *r_thigh, *r_shin, lw - 3, outfit_d,  outline, ow)
        # Foot
        fx, fy = r_foot
        draw.ellipse([fx-8, fy-6, fx+18, fy+8], fill=outfit_d, outline=outline)

        # Right upper arm + forearm + hand
        r_sh  = J("r_shoulder"); r_ua = J("r_upper_arm"); r_fa = J("r_forearm"); r_h = J("r_hand")
        _cap_line(draw, *chest, *r_sh,    lw - 3, outfit_d,  outline, ow)
        _cap_line(draw, *r_sh,  *r_ua,    lw - 2, skin_s,    outline, ow)
        _cap_line(draw, *r_ua,  *r_fa,    lw - 3, skin_s,    outline, ow)
        # Fist (right - back)
        hx, hy = r_h
        draw.ellipse([hx-10, hy-10, hx+10, hy+10], fill=skin_s, outline=outline)

        # ── 3. Torso ──────────────────────────────────────────────────────
        # Pelvis block
        _cap_line(draw, *root, *spine,    lw + 3, outfit,   outline, ow)
        # Torso block (wide)
        _cap_line(draw, *spine, *chest,   lw + 4, outfit,   outline, ow)
        # Torso highlight line
        if p["draw_cel"]:
            mid_x = (spine[0] + chest[0]) / 2 + facing * 3
            mid_y = (spine[1] + chest[1]) / 2
            draw.line([
                (spine[0] + facing * 4, spine[1]),
                (mid_x, mid_y),
                (chest[0] + facing * 3, chest[1])
            ], fill=outfit_l, width=3)

        # ── 4. FRONT limbs (drawn over torso) ────────────────────────────
        # Left thigh + shin + foot
        l_thigh = J("l_thigh"); l_shin = J("l_shin"); l_foot = J("l_foot")
        _cap_line(draw, *root,    *l_thigh,  lw,     outfit,   outline, ow)
        _cap_line(draw, *l_thigh, *l_shin,   lw - 1, outfit,   outline, ow)
        lfx, lfy = l_foot
        draw.ellipse([lfx - 6, lfy - 5, lfx + 20, lfy + 7], fill=outfit, outline=outline)

        # Left upper arm + forearm + fist
        l_sh = J("l_shoulder"); l_ua = J("l_upper_arm"); l_fa = J("l_forearm"); l_h = J("l_hand")
        _cap_line(draw, *chest, *l_sh,    lw - 2, outfit,    outline, ow)
        _cap_line(draw, *l_sh,  *l_ua,    lw,     skin,      outline, ow)
        _cap_line(draw, *l_ua,  *l_fa,    lw - 1, skin,      outline, ow)
        # Fist (left — front)
        lhx, lhy = l_h
        draw.ellipse([lhx - 11, lhy - 11, lhx + 11, lhy + 11], fill=skin, outline=outline)
        # Knuckle detail
        for i in range(3):
            kx = lhx + facing * (i - 1) * 4
            draw.ellipse([kx - 3, lhy - 8, kx + 3, lhy - 2], fill=skin_s, outline=outline, width=1)

        # ── 5. Neck ───────────────────────────────────────────────────────
        _cap_line(draw, *chest, *neck, lw - 3, skin, outline, ow)

        # ── 6. Head ───────────────────────────────────────────────────────
        # Head center is neck tip
        hr = int(BONE_LENGTHS["head"])
        hcx, hcy = int(neck[0]), int(neck[1])
        # Skull
        draw.ellipse([hcx - hr, hcy - hr, hcx + hr, hcy + hr],
                     fill=skin, outline=outline, width=ow)
        # Cel shading highlight
        if p["draw_cel"]:
            draw.ellipse([hcx - hr + 4, hcy - hr + 3,
                          hcx - hr // 3, hcy - hr // 3],
                         fill=(*p["skin_shadow"][:3],), outline=None)

        # ── 7. Hair ───────────────────────────────────────────────────────
        # Hair bun / top
        draw.ellipse([hcx - hr + 2, hcy - hr - 6,
                      hcx + hr - 2, hcy - 4],
                     fill=hair, outline=outline, width=ow - 1)
        # Hair ponytail going back
        ptx = hcx - facing * (hr - 5)
        draw.arc([ptx - 14, hcy - 20, ptx + 14, hcy + 22],
                 start=30, end=210, fill=hair, width=5)

        # ── 8. Face ───────────────────────────────────────────────────────
        # Eyes (position depends on facing direction)
        ex = hcx + facing * (hr // 3)
        ey = hcy - 4
        eye_w, eye_h = 9, 7
        # Eye white
        draw.ellipse([ex - eye_w, ey - eye_h, ex + eye_w, ey + eye_h],
                     fill=(240, 240, 255), outline=outline, width=2)
        # Iris
        draw.ellipse([ex - 4, ey - 4, ex + 4, ey + 4],
                     fill=(30, 20, 80), outline=outline, width=1)
        # Pupil highlight
        draw.ellipse([ex + 1, ey - 2, ex + 3, ey], fill=(255, 255, 255))
        # Eyebrow
        draw.line([(ex - eye_w + 2, ey - eye_h - 4), (ex + eye_w - 2, ey - eye_h - 6)],
                  fill=hair, width=2)

        # Mouth (determined expression)
        mx = hcx + facing * (hr // 5)
        my = hcy + hr // 3
        draw.arc([mx - 7, my - 3, mx + 7, my + 5], start=10, end=170, fill=outline, width=2)

        # ── 9. Outline pass (anime/comic only) ───────────────────────────
        if self.style in ("anime", "comic"):
            self._draw_ink_outline(draw, joints, facing, lw, outline)

        # ── 10. Label overlay ─────────────────────────────────────────────
        if label:
            self._draw_label(draw, label, canvas_w, canvas_h)

        return img

    def _draw_ink_outline(self, draw, joints, facing, lw, outline):
        """Re-trace key outlines with thick ink lines (anime style)."""
        J = lambda n, fb=(400,400): joints.get(n, fb)
        ow = self.palette["outline_width"] + 1

        def thick_line(a, b, w=3):
            draw.line([a, b], fill=outline, width=w)

        # Spine line
        thick_line(J("root"), J("chest"), 4)
        # Shoulder lines
        thick_line(J("chest"), J("l_shoulder"), 3)
        thick_line(J("chest"), J("r_shoulder"), 3)

    def _draw_label(self, draw: ImageDraw.ImageDraw, label: str, w: int, h: int):
        """Draw scene label at the bottom of the frame."""
        box_h = 54
        draw.rectangle([0, h - box_h, w, h], fill=(0, 0, 0, 160))
        # Try to use a font — fall back to default
        try:
            font_size = 26
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", font_size)
        except Exception:
            font = ImageFont.load_default()
        # Text shadow
        draw.text((w // 2 + 2, h - box_h // 2 + 2), label, fill=(0, 0, 0, 200), font=font, anchor="mm")
        draw.text((w // 2,     h - box_h // 2),     label, fill=(255, 255, 255), font=font, anchor="mm")


class FrameRenderer:
    """
    High-level renderer. Takes a Pose, renders it to an Image.
    Wraps CharacterRig + CharacterRenderer.
    """

    def __init__(
        self,
        style: str = "anime",
        bg_hex: str = "#0d0d1a",
        char_hex: str = "#2c3e7a",
        scale: float = 1.0,
    ):
        self.rig = CharacterRig(scale=scale)
        self.renderer = CharacterRenderer(style=style, bg_hex=bg_hex, char_hex=char_hex)

    def render(
        self,
        pose: Pose,
        frame_num: int = 0,
        label: str = "",
        facing: int = 1,
        canvas_w: int = CANVAS_W,
        canvas_h: int = CANVAS_H,
    ) -> Image.Image:
        joints = self.rig.compute_joints(pose)
        return self.renderer.render_frame(
            joints=joints,
            frame_num=frame_num,
            label=label,
            facing=facing,
            canvas_w=canvas_w,
            canvas_h=canvas_h,
        )
