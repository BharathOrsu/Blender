"""
agent/planner.py — The Agentic Brain

This is the intelligence layer. It reads a natural-language prompt
and autonomously decides:
  1. Which actions to perform (jab, cross, kick, elbow, block…)
  2. In what order
  3. For how long (frame counts)
  4. With what timing (fast burst vs slow deliberate)
  5. What visual effects to apply per action

It builds a complete AnimationPlan — the full frame-by-frame script
the renderer will execute.

No external AI API is needed. This is rule-based NLP + a domain
knowledge base about martial arts and animation timing — exactly
like a human animator would plan a fight sequence from a brief.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Tuple, Optional
from core.poses import ACTION_SEQUENCES, ALL_POSES


# ── VFX tags the planner can attach to any action frame range ─────────────
VFX_SPEED_LINES  = "speed_lines"
VFX_IMPACT_FLASH = "impact_flash"
VFX_MOTION_BLUR  = "motion_blur"
VFX_DUST_PUFF    = "dust_puff"
VFX_SWEAT_DROPS  = "sweat_drops"
VFX_FOCUS_LINES  = "focus_lines"
VFX_AFTERIMAGE   = "afterimage"
VFX_SHOCKWAVE    = "shockwave"


@dataclass
class ActionBeat:
    """One action in the animation plan."""
    action_name: str           # key in ACTION_SEQUENCES
    label: str                 # human-readable scene label
    vfx: List[str]             # list of VFX effect tags
    speed_multiplier: float    # 1.0 = normal, 0.5 = slow-mo, 2.0 = fast
    impact_frame_offset: int   # which frame within action gets impact VFX
    description: str           # agent's reasoning


@dataclass
class AnimationPlan:
    """
    The complete animation script produced by the planner.
    Contains ordered beats the renderer will execute one by one.
    """
    title: str
    prompt: str
    style: str               # 'anime' | 'comic' | 'realistic' | 'sketch'
    fps: int
    background_color: str    # hex color
    character_color: str     # primary color of the character
    beats: List[ActionBeat]
    agent_reasoning: List[str]   # log of agent decisions


# ── Keyword → Action mapping ──────────────────────────────────────────────

KEYWORD_MAP = {
    # Jab
    "jab": "jab",
    "quick punch": "jab",
    "lead punch": "jab",
    "straight left": "jab",
    "flicker": "jab",

    # Cross
    "cross": "cross",
    "right hand": "cross",
    "straight right": "cross",
    "power punch": "cross",
    "overhand": "cross",

    # Jab-cross combo
    "one two": "jab_cross",
    "1-2": "jab_cross",
    "double punch": "jab_cross",
    "jab cross": "jab_cross",
    "combination punch": "jab_cross",

    # Roundhouse kick
    "roundhouse": "roundhouse_kick",
    "round kick": "roundhouse_kick",
    "high kick": "roundhouse_kick",
    "turning kick": "roundhouse_kick",
    "wheel kick": "roundhouse_kick",
    "kick": "roundhouse_kick",
    "side kick": "roundhouse_kick",

    # Elbow
    "elbow": "elbow_strike",
    "elbow strike": "elbow_strike",
    "elbow smash": "elbow_strike",

    # Knee
    "knee": "knee_strike",
    "knee strike": "knee_strike",
    "knee lift": "knee_strike",
    "clinch": "knee_strike",

    # Uppercut
    "uppercut": "uppercut",
    "upper cut": "uppercut",
    "rising punch": "uppercut",
    "hook": "uppercut",
    "shovel hook": "uppercut",

    # Combo
    "combo": "combo_jab_cross_kick",
    "combination": "combo_jab_cross_kick",
    "full combo": "combo_jab_cross_kick",
    "flurry": "combo_jab_cross_kick",
    "barrage": "combo_jab_cross_kick",
    "sequence": "combo_jab_cross_kick",
    "full sequence": "combo_jab_cross_kick",
    "complete combo": "combo_jab_cross_kick",

    # Block / defence
    "block": "high_block",
    "defend": "high_block",
    "guard": "high_block",
    "parry": "high_block",
    "deflect": "high_block",
    "protect": "high_block",
    "low block": "low_block",
    "sweep block": "low_block",

    # Rest
    "rest": "rest",
    "stance": "rest",
    "stand": "rest",
    "ready": "rest",
    "prepare": "rest",
    "center": "rest",
    "breathe": "rest",
}

# VFX for each action type
ACTION_VFX_MAP = {
    "jab":               [VFX_SPEED_LINES, VFX_MOTION_BLUR],
    "cross":             [VFX_SPEED_LINES, VFX_IMPACT_FLASH, VFX_MOTION_BLUR],
    "jab_cross":         [VFX_SPEED_LINES, VFX_IMPACT_FLASH, VFX_MOTION_BLUR],
    "roundhouse_kick":   [VFX_SPEED_LINES, VFX_IMPACT_FLASH, VFX_DUST_PUFF, VFX_MOTION_BLUR],
    "elbow_strike":      [VFX_IMPACT_FLASH, VFX_SHOCKWAVE, VFX_MOTION_BLUR],
    "knee_strike":       [VFX_IMPACT_FLASH, VFX_DUST_PUFF, VFX_MOTION_BLUR],
    "uppercut":          [VFX_SPEED_LINES, VFX_IMPACT_FLASH, VFX_SHOCKWAVE, VFX_MOTION_BLUR],
    "combo_jab_cross_kick": [VFX_SPEED_LINES, VFX_IMPACT_FLASH, VFX_AFTERIMAGE, VFX_MOTION_BLUR, VFX_SHOCKWAVE],
    "high_block":        [VFX_FOCUS_LINES],
    "low_block":         [VFX_FOCUS_LINES],
    "rest":              [],
}

ACTION_LABELS = {
    "jab":               "Jab",
    "cross":             "Cross",
    "jab_cross":         "Jab — Cross",
    "roundhouse_kick":   "Roundhouse Kick",
    "elbow_strike":      "Elbow Strike",
    "knee_strike":       "Knee Strike",
    "uppercut":          "Uppercut",
    "combo_jab_cross_kick": "Full Combo",
    "high_block":        "High Block",
    "low_block":         "Low Block",
    "rest":              "Ready Stance",
}

ACTION_IMPACT_FRAME = {
    "jab":               2,   # impact near peak frame
    "cross":             3,
    "jab_cross":         6,
    "roundhouse_kick":   4,
    "elbow_strike":      2,
    "knee_strike":       4,
    "uppercut":          3,
    "combo_jab_cross_kick": 6,
    "high_block":        3,
    "low_block":         3,
    "rest":              0,
}


class AnimationPlanner:
    """
    The agentic planner.

    Given a text prompt, it:
    1. Extracts intent via keyword matching
    2. Selects ordered action beats
    3. Decides style, timing, VFX per beat
    4. Returns a complete AnimationPlan

    This mimics how a human story-board artist reads a fight brief
    and translates it into scene-by-scene action beats.
    """

    def __init__(self):
        self.reasoning_log: List[str] = []

    def _log(self, msg: str):
        self.reasoning_log.append(msg)

    def plan(self, prompt: str, style: str = "anime", fps: int = 24) -> AnimationPlan:
        self.reasoning_log = []
        prompt_lower = prompt.lower()

        self._log(f"[AGENT] Reading prompt: '{prompt}'")
        self._log(f"[AGENT] Style: {style} | FPS: {fps}")

        # ── Extract style hints from prompt ──────────────────────────────
        if any(w in prompt_lower for w in ["anime", "manga", "cartoon"]):
            style = "anime"
        elif any(w in prompt_lower for w in ["comic", "graphic novel", "ink"]):
            style = "comic"
        elif any(w in prompt_lower for w in ["sketch", "pencil", "draft"]):
            style = "sketch"
        elif any(w in prompt_lower for w in ["realistic", "real", "photorealistic"]):
            style = "realistic"

        self._log(f"[AGENT] Detected style: {style}")

        # ── Extract speed hints ───────────────────────────────────────────
        speed = 1.0
        if any(w in prompt_lower for w in ["slow", "slow motion", "slow-mo", "deliberate"]):
            speed = 0.6
            self._log("[AGENT] Slow-motion mode detected")
        elif any(w in prompt_lower for w in ["fast", "rapid", "explosive", "quick", "blur", "lightning"]):
            speed = 1.4
            self._log("[AGENT] Fast/explosive mode detected")
        elif any(w in prompt_lower for w in ["intense", "powerful", "brutal", "heavy"]):
            speed = 1.2
            self._log("[AGENT] High-intensity mode detected")

        # ── Extract action beats ──────────────────────────────────────────
        beats = self._extract_beats(prompt_lower, speed, style)

        # ── Always open with guard stance ────────────────────────────────
        if not beats or beats[0].action_name != "rest":
            opener = ActionBeat(
                action_name="rest",
                label="Ready Stance",
                vfx=[],
                speed_multiplier=1.0,
                impact_frame_offset=0,
                description="Character enters fighting stance",
            )
            beats.insert(0, opener)
            self._log("[AGENT] Inserted opening ready stance")

        # ── Always close with rest ────────────────────────────────────────
        if beats[-1].action_name != "rest":
            closer = ActionBeat(
                action_name="rest",
                label="Return to Guard",
                vfx=[],
                speed_multiplier=1.0,
                impact_frame_offset=0,
                description="Character returns to fighting stance after combination",
            )
            beats.append(closer)
            self._log("[AGENT] Inserted closing stance return")

        # ── Choose colors from style ──────────────────────────────────────
        bg_color, char_color = self._pick_colors(style, prompt_lower)

        self._log(f"[AGENT] Plan complete: {len(beats)} beats, {sum(self._beat_frames(b) for b in beats)} total frames")

        return AnimationPlan(
            title=self._make_title(beats),
            prompt=prompt,
            style=style,
            fps=fps,
            background_color=bg_color,
            character_color=char_color,
            beats=beats,
            agent_reasoning=list(self.reasoning_log),
        )

    def _extract_beats(self, prompt_lower: str, speed: float, style: str) -> List[ActionBeat]:
        beats: List[ActionBeat] = []
        matched_positions = []

        # Multi-word first, then single
        sorted_keywords = sorted(KEYWORD_MAP.keys(), key=lambda k: -len(k))

        for kw in sorted_keywords:
            idx = prompt_lower.find(kw)
            if idx == -1:
                continue
            # Don't double-match overlapping spans
            overlaps = any(abs(idx - p) < len(kw) for p in matched_positions)
            if overlaps:
                continue
            matched_positions.append(idx)
            action = KEYWORD_MAP[kw]
            beat = self._make_beat(action, speed, style, f"matched keyword '{kw}'")
            beats.append((idx, beat))
            self._log(f"[AGENT] Keyword '{kw}' → action '{action}' at position {idx}")

        # Sort by position in sentence (narrative order)
        beats.sort(key=lambda x: x[0])
        result = [b for _, b in beats]

        # Fallback: if nothing matched, infer from general context
        if not result:
            self._log("[AGENT] No specific keywords found — inferring from context")
            if any(w in prompt_lower for w in ["fight", "battle", "combat", "spar", "train"]):
                result = [
                    self._make_beat("jab_cross",         speed, style, "inferred from 'fight/combat'"),
                    self._make_beat("roundhouse_kick",   speed, style, "inferred — standard fight combo"),
                    self._make_beat("combo_jab_cross_kick", speed, style, "inferred — finale combo"),
                ]
                self._log("[AGENT] Inferred full fight combo from context")
            elif any(w in prompt_lower for w in ["warm", "practice", "drill", "train"]):
                result = [
                    self._make_beat("jab",     speed, style, "inferred from 'training/drill'"),
                    self._make_beat("cross",   speed, style, "inferred from 'training/drill'"),
                    self._make_beat("jab_cross", speed, style, "inferred — combo drill"),
                ]
                self._log("[AGENT] Inferred training drill from context")
            elif any(w in prompt_lower for w in ["defend", "protect", "block", "evade"]):
                result = [
                    self._make_beat("high_block", speed, style, "inferred from 'defend/protect'"),
                    self._make_beat("low_block",  speed, style, "inferred — defensive sequence"),
                    self._make_beat("jab",        speed, style, "inferred — counter-attack"),
                ]
                self._log("[AGENT] Inferred defensive sequence from context")
            else:
                # Default: iconic martial arts demo
                result = [
                    self._make_beat("jab",               speed, style, "default sequence"),
                    self._make_beat("cross",             speed, style, "default sequence"),
                    self._make_beat("roundhouse_kick",   speed, style, "default sequence"),
                    self._make_beat("elbow_strike",      speed, style, "default sequence"),
                ]
                self._log("[AGENT] Using default martial arts demonstration sequence")

        return result

    def _make_beat(self, action: str, speed: float, style: str, reason: str) -> ActionBeat:
        vfx = list(ACTION_VFX_MAP.get(action, []))
        # Anime style gets afterimage on fast combos
        if style == "anime" and action in ("combo_jab_cross_kick", "jab_cross"):
            if VFX_AFTERIMAGE not in vfx:
                vfx.append(VFX_AFTERIMAGE)
        # Sketch style reduces VFX
        if style == "sketch":
            vfx = [v for v in vfx if v not in (VFX_IMPACT_FLASH, VFX_SHOCKWAVE)]

        return ActionBeat(
            action_name=action,
            label=ACTION_LABELS.get(action, action),
            vfx=vfx,
            speed_multiplier=speed,
            impact_frame_offset=ACTION_IMPACT_FRAME.get(action, 2),
            description=reason,
        )

    def _beat_frames(self, beat: ActionBeat) -> int:
        seq = ACTION_SEQUENCES.get(beat.action_name, [])
        return sum(fc for _, fc, _ in seq)

    def _pick_colors(self, style: str, prompt: str) -> Tuple[str, str]:
        # Background
        if "night" in prompt or "dark" in prompt:
            bg = "#0a0a14"
        elif "dojo" in prompt or "wood" in prompt:
            bg = "#1a0e08"
        elif "arena" in prompt or "ring" in prompt:
            bg = "#0d1520"
        elif style == "anime":
            bg = "#0d0d1a"
        elif style == "comic":
            bg = "#faf0dc"
        elif style == "sketch":
            bg = "#f5f0e8"
        else:
            bg = "#0a0f1e"

        # Character primary color
        if "red" in prompt:
            char = "#c0392b"
        elif "blue" in prompt:
            char = "#2980b9"
        elif "white" in prompt:
            char = "#ecf0f1"
        elif "black" in prompt:
            char = "#1a1a2e"
        elif style == "anime":
            char = "#2c3e7a"
        elif style == "comic":
            char = "#8b0000"
        else:
            char = "#2c3e50"

        return bg, char

    def _make_title(self, beats: List[ActionBeat]) -> str:
        action_labels = [b.label for b in beats if b.action_name != "rest"]
        if not action_labels:
            return "Martial Arts Animation"
        if len(action_labels) == 1:
            return action_labels[0]
        if len(action_labels) <= 3:
            return " | ".join(action_labels)
        return f"{action_labels[0]} → {action_labels[1]} → ... → {action_labels[-1]}"
