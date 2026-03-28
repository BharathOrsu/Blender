"""
core/rig.py — Character Skeletal Rig System

This is the equivalent of a Blender armature / character rig.
Every body part is a BONE with:
  - a parent bone
  - a length (in pixels)
  - a local angle (rotation relative to parent)

Forward Kinematics (FK) computes the world (x,y) position of every
joint by walking down the bone chain from root → tip.

The renderer then draws the character by connecting joint positions
with styled limb shapes (capsules, circles, polygons).

Joint Hierarchy:
                    [root/hip]
                   /          \\
           [spine]            [l_thigh]  [r_thigh]
              |                  |            |
           [chest]           [l_shin]    [r_shin]
           /     \\               |            |
      [l_shoulder] [r_shoulder] [l_foot]  [r_foot]
           |             |
       [l_elbow]     [r_elbow]
           |             |
       [l_wrist]     [r_wrist]
           |
        [head] (from chest/neck)
"""

from __future__ import annotations
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


# ── Bone lengths (in canvas pixels, for a 720px-tall canvas) ─────────────
BONE_LENGTHS = {
    "root":        0,
    "spine":       60,
    "chest":       50,
    "neck":        20,
    "head":        38,      # radius, not length
    "l_shoulder":  22,
    "r_shoulder":  22,
    "l_upper_arm": 65,
    "r_upper_arm": 65,
    "l_forearm":   55,
    "r_forearm":   55,
    "l_hand":      18,
    "r_hand":      18,
    "l_thigh":     75,
    "r_thigh":     75,
    "l_shin":      70,
    "r_shin":      70,
    "l_foot":      28,
    "r_foot":      28,
}

# Bone parent relationships
BONE_PARENTS = {
    "root":        None,
    "spine":       "root",
    "chest":       "spine",
    "neck":        "chest",
    "head":        "neck",
    "l_shoulder":  "chest",
    "r_shoulder":  "chest",
    "l_upper_arm": "l_shoulder",
    "r_upper_arm": "r_shoulder",
    "l_forearm":   "l_upper_arm",
    "r_forearm":   "r_upper_arm",
    "l_hand":      "l_forearm",
    "r_hand":      "r_forearm",
    "l_thigh":     "root",
    "r_thigh":     "root",
    "l_shin":      "l_thigh",
    "r_shin":      "r_thigh",
    "l_foot":      "l_shin",
    "r_foot":      "r_shin",
}

# Draw order — back limbs first, then torso, then front limbs
DRAW_ORDER = [
    # Back limbs (drawn first, appear behind)
    "r_thigh", "r_shin", "r_foot",
    "r_shoulder", "r_upper_arm", "r_forearm", "r_hand",
    # Torso
    "root", "spine", "chest", "neck",
    # Front limbs
    "l_thigh", "l_shin", "l_foot",
    "l_shoulder", "l_upper_arm", "l_forearm", "l_hand",
    # Head on top
    "head",
]


@dataclass
class Pose:
    """
    A pose is a dictionary of world angles (in degrees) for every bone.
    Angle 0  = pointing right (east)
    Angle 90 = pointing up (north) — screen coords flipped so 90 = upward
    """
    name: str
    angles: Dict[str, float]   # bone_name → absolute world angle (degrees)
    root_pos: Tuple[float, float] = (400, 400)  # hip world position


@dataclass
class Joint:
    """Computed world position of a joint endpoint."""
    name: str
    x: float
    y: float


class CharacterRig:
    """
    The character rig. Given a Pose, computes world (x,y) for every joint.
    This is Forward Kinematics — walk the bone chain from root outward.
    """

    def __init__(self, scale: float = 1.0):
        self.scale = scale
        self.lengths = {k: v * scale for k, v in BONE_LENGTHS.items()}

    def compute_joints(self, pose: Pose) -> Dict[str, Tuple[float, float]]:
        """
        Given a Pose (angles dict + root_pos), return world (x,y) for every joint.
        
        Returns dict: bone_name → (tip_x, tip_y)
        The 'root' entry gives the hip position.
        Special bones: head gives center of head circle.
        """
        joints: Dict[str, Tuple[float, float]] = {}

        # Root = hip
        joints["root"] = pose.root_pos

        # BFS walk down hierarchy
        visited = {"root"}
        queue = [b for b, p in BONE_PARENTS.items() if p == "root"]

        # Full traversal order (topological)
        all_bones = self._topo_order()

        for bone in all_bones:
            if bone == "root":
                continue
            parent = BONE_PARENTS[bone]
            if parent not in joints:
                continue

            parent_pos = joints[parent]
            angle_deg = pose.angles.get(bone, -90.0)  # default pointing up
            angle_rad = math.radians(angle_deg)

            length = self.lengths.get(bone, 0)
            # Screen coords: y increases downward, so sin is inverted
            tip_x = parent_pos[0] + length * math.cos(angle_rad)
            tip_y = parent_pos[1] - length * math.sin(angle_rad)

            joints[bone] = (tip_x, tip_y)

        return joints

    def _topo_order(self) -> List[str]:
        """Return bones in topological order (parents before children)."""
        order = []
        remaining = set(BONE_PARENTS.keys())
        added = {"root"}
        order.append("root")
        remaining.discard("root")

        max_iter = len(BONE_PARENTS) + 5
        i = 0
        while remaining and i < max_iter:
            i += 1
            for bone in list(remaining):
                parent = BONE_PARENTS[bone]
                if parent in added:
                    order.append(bone)
                    added.add(bone)
                    remaining.discard(bone)
        return order


def lerp_pose(pose_a: Pose, pose_b: Pose, t: float, name: str = "lerp") -> Pose:
    """
    Linearly interpolate between two poses.
    t=0 → pose_a, t=1 → pose_b
    Handles angle wraparound correctly.
    """
    def lerp_angle(a: float, b: float, t: float) -> float:
        # Shortest path around the circle
        diff = ((b - a) + 180) % 360 - 180
        return a + diff * t

    all_bones = set(pose_a.angles) | set(pose_b.angles)
    angles = {}
    for bone in all_bones:
        a = pose_a.angles.get(bone, 0.0)
        b = pose_b.angles.get(bone, 0.0)
        angles[bone] = lerp_angle(a, b, t)

    rx = pose_a.root_pos[0] + (pose_b.root_pos[0] - pose_a.root_pos[0]) * t
    ry = pose_a.root_pos[1] + (pose_b.root_pos[1] - pose_a.root_pos[1]) * t

    return Pose(name=name, angles=angles, root_pos=(rx, ry))


def ease_in_out(t: float) -> float:
    """Smooth step easing — slow start, fast middle, slow end."""
    return t * t * (3 - 2 * t)


def ease_in(t: float) -> float:
    """Accelerate from zero."""
    return t * t * t


def ease_out(t: float) -> float:
    """Decelerate to zero."""
    return 1 - (1 - t) ** 3


def ease_bounce(t: float) -> float:
    """Bounce at the end — like a punch impact."""
    if t < 0.5:
        return ease_in(t * 2) * 0.5
    else:
        return 1 - ease_in((1 - t) * 2) * 0.5
