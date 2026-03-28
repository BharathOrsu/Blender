"""
engine/inbetweener.py — The Inbetweening Engine

In traditional animation, the LEAD ANIMATOR draws keyframes.
The INBETWEENER draws all the frames in between.

This module:
1. Takes two keyframe Poses
2. Generates N intermediate Poses
3. Applies easing curves (ease_in, ease_out, ease_in_out, bounce)
4. Returns a list of Poses for the renderer

This is pure math — interpolating joint angles over time.
Exactly what a human inbetweener does, but computed in milliseconds.
"""

from __future__ import annotations

import math
from typing import List, Tuple

from core.rig import (
    Pose, lerp_pose,
    ease_in, ease_out, ease_in_out, ease_bounce
)
from core.poses import ACTION_SEQUENCES, ALL_POSES


EASING_FNS = {
    "linear":       lambda t: t,
    "ease_in":      ease_in,
    "ease_out":     ease_out,
    "ease_in_out":  ease_in_out,
    "bounce":       ease_bounce,
}


def generate_inbetweens(
    pose_a: Pose,
    pose_b: Pose,
    frame_count: int,
    easing: str = "ease_in_out",
    speed_multiplier: float = 1.0,
) -> List[Pose]:
    """
    Generate `frame_count` frames interpolating from pose_a to pose_b.
    Returns a list of Pose objects (one per frame).
    
    speed_multiplier < 1.0 → slow motion (more frames at slow t values)
    speed_multiplier > 1.0 → fast (compress time, sharper movement)
    """
    ease_fn = EASING_FNS.get(easing, ease_in_out)
    frames = []

    for i in range(frame_count):
        # Raw t: 0 → 1 over the frame_count
        raw_t = i / max(frame_count - 1, 1)

        # Apply speed curve: slower = more frames near start, faster = compressed
        if speed_multiplier != 1.0:
            raw_t = min(1.0, raw_t * speed_multiplier)

        t = ease_fn(min(1.0, max(0.0, raw_t)))
        frame_pose = lerp_pose(pose_a, pose_b, t, name=f"inbetween_{i}")
        frames.append(frame_pose)

    return frames


def expand_action_sequence(
    action_name: str,
    speed_multiplier: float = 1.0,
    start_pose: Pose | None = None,
) -> List[Tuple[Pose, int, str]]:
    """
    Given an action name (e.g. 'jab'), expand it into a full list of
    (pose, frame_idx_within_action, keyframe_label) tuples
    using the ACTION_SEQUENCES definition.

    Returns list of (Pose, global_frame_index, label_string).
    """
    seq = ACTION_SEQUENCES.get(action_name, [])
    if not seq:
        return []

    result = []
    prev_pose = start_pose or ALL_POSES.get(seq[0][0], list(ALL_POSES.values())[0])

    for pose_name, frame_count, easing in seq:
        target_pose = ALL_POSES.get(pose_name)
        if target_pose is None:
            continue

        # Adjust frame count for speed
        adjusted_count = max(2, int(frame_count / speed_multiplier))

        frames = generate_inbetweens(
            pose_a=prev_pose,
            pose_b=target_pose,
            frame_count=adjusted_count,
            easing=easing,
            speed_multiplier=1.0,  # already applied above
        )
        for f in frames:
            result.append((f, pose_name))

        prev_pose = target_pose

    return result


def build_full_frame_sequence(
    beats: list,  # List[ActionBeat]
    fps: int = 24,
) -> List[Tuple[Pose, str, str, int]]:
    """
    Build the complete list of (pose, action_name, label, beat_index)
    for every single frame of the animation.

    beats: list of ActionBeat objects from the planner.
    Returns: list of (Pose, action_name, beat_label, beat_index)
    """
    full_sequence = []
    prev_pose = ALL_POSES["rest_stance"]

    for beat_idx, beat in enumerate(beats):
        action_name = beat.action_name
        speed_mult  = beat.speed_multiplier
        label       = beat.label

        # Expand action into individual frames
        frame_tuples = expand_action_sequence(
            action_name=action_name,
            speed_multiplier=speed_mult,
            start_pose=prev_pose,
        )

        for pose, pose_name in frame_tuples:
            full_sequence.append((pose, action_name, label, beat_idx))

        # Update prev_pose for continuity between beats
        seq = ACTION_SEQUENCES.get(action_name, [])
        if seq:
            last_pose_name = seq[-1][0]
            prev_pose = ALL_POSES.get(last_pose_name, prev_pose)

    return full_sequence
