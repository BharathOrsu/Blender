"""
core/poses.py — Master Pose Library

Every pose is defined as a dictionary of WORLD angles (degrees) for each bone.
Angle convention:
    0°   = pointing RIGHT (east)
   90°   = pointing UP   (north, since we flip y for screen)
  180°   = pointing LEFT (west)
  -90°   = pointing DOWN (south)

Think of these like an animator's model sheets — the reference poses
for every action. The agent selects and sequences these.

Each action has multiple keyframes:
  [rest] → [wind_up] → [peak] → [follow_through] → [recovery] → [rest]

Angles are defined for a character facing RIGHT (→).
The renderer can mirror them for facing LEFT.
"""

from __future__ import annotations
from core.rig import Pose

# ── Canvas defaults ──────────────────────────────────────────────────────
# Character root (hip) sits at roughly centre-low on a 800x720 canvas
HIP_CENTER   = (400, 430)
HIP_FORWARD  = (420, 430)   # slightly forward when attacking
HIP_BACK     = (380, 430)   # slightly back when defending
HIP_LOW      = (400, 470)   # low stance (kick, crouch)
HIP_CROUCH   = (400, 490)   # deep crouch
HIP_JUMP     = (400, 320)   # airborne


# ═══════════════════════════════════════════════════════════════════════════
# BASE / NEUTRAL POSES
# ═══════════════════════════════════════════════════════════════════════════

REST_STANCE = Pose(
    name="rest_stance",
    root_pos=HIP_CENTER,
    angles={
        # Spine / torso — vertical
        "spine":       90,
        "chest":       90,
        "neck":        90,
        "head":        90,
        # Shoulders — slight angle outward
        "l_shoulder":  130,
        "r_shoulder":  50,
        # Arms — hanging down with slight bend
        "l_upper_arm": -75,
        "r_upper_arm": -75,
        "l_forearm":   -80,
        "r_forearm":   -80,
        "l_hand":      -85,
        "r_hand":      -85,
        # Legs — standing straight
        "l_thigh":     -88,
        "r_thigh":     -88,
        "l_shin":      -92,
        "r_shin":      -92,
        "l_foot":      0,
        "r_foot":      0,
    }
)

GUARD_STANCE = Pose(
    name="guard_stance",
    root_pos=HIP_CENTER,
    angles={
        "spine":       85,
        "chest":       85,
        "neck":        88,
        "head":        88,
        "l_shoulder":  155,
        "r_shoulder":  25,
        # Lead arm (left) up in guard
        "l_upper_arm": 30,
        "l_forearm":   95,
        "l_hand":      95,
        # Rear arm (right) at chin
        "r_upper_arm": 140,
        "r_forearm":   95,
        "r_hand":      90,
        # Fighting stance — feet apart, slight crouch
        "l_thigh":     -75,
        "r_thigh":     -100,
        "l_shin":      -80,
        "r_shin":      -105,
        "l_foot":      15,
        "r_foot":      -15,
    }
)


# ═══════════════════════════════════════════════════════════════════════════
# JAB (LEFT PUNCH)
# ═══════════════════════════════════════════════════════════════════════════

JAB_WINDUP = Pose(
    name="jab_windup",
    root_pos=HIP_CENTER,
    angles={
        "spine":       83,
        "chest":       80,
        "neck":        85,
        "head":        85,
        "l_shoulder":  160,
        "r_shoulder":  20,
        # Lead arm retracting slightly
        "l_upper_arm": 170,
        "l_forearm":   90,
        "l_hand":      85,
        # Rear arm ready
        "r_upper_arm": 135,
        "r_forearm":   95,
        "r_hand":      90,
        "l_thigh":     -72,
        "r_thigh":     -105,
        "l_shin":      -78,
        "r_shin":      -108,
        "l_foot":      18,
        "r_foot":      -18,
    }
)

JAB_EXTEND = Pose(
    name="jab_extend",
    root_pos=HIP_FORWARD,
    angles={
        "spine":       78,
        "chest":       75,
        "neck":        80,
        "head":        80,
        "l_shoulder":  165,
        "r_shoulder":  15,
        # JAB — left arm FULLY EXTENDED forward (0° = right)
        "l_upper_arm": 5,
        "l_forearm":   2,
        "l_hand":      0,
        # Rear guard still up
        "r_upper_arm": 140,
        "r_forearm":   95,
        "r_hand":      90,
        # Body rotates into punch — lean forward
        "l_thigh":     -68,
        "r_thigh":     -108,
        "l_shin":      -75,
        "r_shin":      -112,
        "l_foot":      20,
        "r_foot":      -20,
    }
)

JAB_RECOIL = Pose(
    name="jab_recoil",
    root_pos=HIP_CENTER,
    angles={
        "spine":       82,
        "chest":       80,
        "neck":        85,
        "head":        86,
        "l_shoulder":  158,
        "r_shoulder":  22,
        # Arm snapping back — halfway
        "l_upper_arm": 60,
        "l_forearm":   85,
        "l_hand":      82,
        "r_upper_arm": 138,
        "r_forearm":   95,
        "r_hand":      90,
        "l_thigh":     -73,
        "r_thigh":     -103,
        "l_shin":      -79,
        "r_shin":      -106,
        "l_foot":      16,
        "r_foot":      -16,
    }
)


# ═══════════════════════════════════════════════════════════════════════════
# CROSS (RIGHT POWER PUNCH)
# ═══════════════════════════════════════════════════════════════════════════

CROSS_WINDUP = Pose(
    name="cross_windup",
    root_pos=HIP_CENTER,
    angles={
        "spine":       80,
        "chest":       78,
        "neck":        83,
        "head":        83,
        "l_shoulder":  150,
        "r_shoulder":  22,
        # Lead arm guard
        "l_upper_arm": 20,
        "l_forearm":   92,
        "l_hand":      90,
        # Rear arm loading — pulled back, shoulder rotated
        "r_upper_arm": 175,
        "r_forearm":   100,
        "r_hand":      95,
        # Hip rotation — rear hip loads
        "l_thigh":     -70,
        "r_thigh":     -112,
        "l_shin":      -76,
        "r_shin":      -115,
        "l_foot":      22,
        "r_foot":      -25,
    }
)

CROSS_EXTEND = Pose(
    name="cross_extend",
    root_pos=HIP_FORWARD,
    angles={
        "spine":       72,
        "chest":       68,
        "neck":        75,
        "head":        75,
        "l_shoulder":  145,
        "r_shoulder":  10,
        # Lead arm — pulls back as cross fires
        "l_upper_arm": 165,
        "l_forearm":   100,
        "l_hand":      95,
        # CROSS fully extended — right arm straight out
        "r_upper_arm": 8,
        "r_forearm":   4,
        "r_hand":      0,
        # Full hip rotation drives the cross
        "l_thigh":     -65,
        "r_thigh":     -115,
        "l_shin":      -72,
        "r_shin":      -118,
        "l_foot":      25,
        "r_foot":      -28,
    }
)

CROSS_RECOIL = Pose(
    name="cross_recoil",
    root_pos=HIP_CENTER,
    angles={
        "spine":       82,
        "chest":       80,
        "neck":        84,
        "head":        84,
        "l_shoulder":  152,
        "r_shoulder":  20,
        "l_upper_arm": 25,
        "l_forearm":   93,
        "l_hand":      90,
        "r_upper_arm": 65,
        "r_forearm":   90,
        "r_hand":      88,
        "l_thigh":     -72,
        "r_thigh":     -105,
        "l_shin":      -77,
        "r_shin":      -108,
        "l_foot":      18,
        "r_foot":      -20,
    }
)


# ═══════════════════════════════════════════════════════════════════════════
# ROUNDHOUSE KICK (RIGHT LEG)
# ═══════════════════════════════════════════════════════════════════════════

KICK_CHAMBER = Pose(
    name="kick_chamber",
    root_pos=HIP_LOW,
    angles={
        "spine":       85,
        "chest":       82,
        "neck":        86,
        "head":        86,
        "l_shoulder":  145,
        "r_shoulder":  35,
        "l_upper_arm": 10,
        "l_forearm":   88,
        "l_hand":      85,
        "r_upper_arm": 155,
        "r_forearm":   88,
        "r_hand":      85,
        # Plant leg
        "l_thigh":     -85,
        "l_shin":      -90,
        "l_foot":      0,
        # Kicking leg CHAMBERED — knee raised high
        "r_thigh":     55,
        "r_shin":      -30,
        "r_foot":      -60,
    }
)

KICK_EXTEND = Pose(
    name="kick_extend",
    root_pos=HIP_LOW,
    angles={
        "spine":       78,
        "chest":       75,
        "neck":        80,
        "head":        80,
        "l_shoulder":  140,
        "r_shoulder":  40,
        # Arms out for balance
        "l_upper_arm": -5,
        "l_forearm":   80,
        "l_hand":      75,
        "r_upper_arm": 160,
        "r_forearm":   80,
        "r_hand":      75,
        # Plant leg
        "l_thigh":     -83,
        "l_shin":      -88,
        "l_foot":      0,
        # Kicking leg — FULLY EXTENDED at height (near horizontal)
        "r_thigh":     15,
        "r_shin":      10,
        "r_foot":      5,
    }
)

KICK_RECOIL = Pose(
    name="kick_recoil",
    root_pos=HIP_LOW,
    angles={
        "spine":       83,
        "chest":       80,
        "neck":        85,
        "head":        85,
        "l_shoulder":  145,
        "r_shoulder":  35,
        "l_upper_arm": 8,
        "l_forearm":   85,
        "l_hand":      82,
        "r_upper_arm": 155,
        "r_forearm":   85,
        "r_hand":      82,
        "l_thigh":     -84,
        "l_shin":      -89,
        "l_foot":      0,
        # Leg snapping back
        "r_thigh":     35,
        "r_shin":      -20,
        "r_foot":      -45,
    }
)

KICK_LAND = Pose(
    name="kick_land",
    root_pos=HIP_CENTER,
    angles={
        "spine":       84,
        "chest":       82,
        "neck":        86,
        "head":        86,
        "l_shoulder":  148,
        "r_shoulder":  32,
        "l_upper_arm": 15,
        "l_forearm":   90,
        "l_hand":      87,
        "r_upper_arm": 148,
        "r_forearm":   90,
        "r_hand":      87,
        # Back to fighting stance
        "l_thigh":     -76,
        "r_thigh":     -102,
        "l_shin":      -80,
        "r_shin":      -106,
        "l_foot":      16,
        "r_foot":      -18,
    }
)


# ═══════════════════════════════════════════════════════════════════════════
# ELBOW STRIKE
# ═══════════════════════════════════════════════════════════════════════════

ELBOW_WINDUP = Pose(
    name="elbow_windup",
    root_pos=HIP_CENTER,
    angles={
        "spine":       82,
        "chest":       80,
        "neck":        84,
        "head":        84,
        "l_shoulder":  152,
        "r_shoulder":  25,
        # Elbow loaded — arm pulled WAY back, elbow forward
        "l_upper_arm": 145,
        "l_forearm":   130,
        "l_hand":      125,
        "r_upper_arm": 140,
        "r_forearm":   95,
        "r_hand":      90,
        "l_thigh":     -73,
        "r_thigh":     -104,
        "l_shin":      -78,
        "r_shin":      -107,
        "l_foot":      17,
        "r_foot":      -19,
    }
)

ELBOW_STRIKE = Pose(
    name="elbow_strike",
    root_pos=HIP_FORWARD,
    angles={
        "spine":       75,
        "chest":       72,
        "neck":        78,
        "head":        78,
        "l_shoulder":  158,
        "r_shoulder":  18,
        # ELBOW STRIKE — arm folded, elbow tip forward (horizontal)
        "l_upper_arm": 2,
        "l_forearm":   145,
        "l_hand":      140,
        "r_upper_arm": 145,
        "r_forearm":   95,
        "r_hand":      90,
        "l_thigh":     -67,
        "r_thigh":     -110,
        "l_shin":      -73,
        "r_shin":      -114,
        "l_foot":      22,
        "r_foot":      -23,
    }
)

ELBOW_RECOIL = Pose(
    name="elbow_recoil",
    root_pos=HIP_CENTER,
    angles={
        "spine":       82,
        "chest":       80,
        "neck":        84,
        "head":        84,
        "l_shoulder":  153,
        "r_shoulder":  24,
        "l_upper_arm": 40,
        "l_forearm":   120,
        "l_hand":      115,
        "r_upper_arm": 140,
        "r_forearm":   95,
        "r_hand":      90,
        "l_thigh":     -74,
        "r_thigh":     -103,
        "l_shin":      -79,
        "r_shin":      -106,
        "l_foot":      16,
        "r_foot":      -18,
    }
)


# ═══════════════════════════════════════════════════════════════════════════
# BLOCK / DEFENSIVE
# ═══════════════════════════════════════════════════════════════════════════

HIGH_BLOCK = Pose(
    name="high_block",
    root_pos=HIP_CENTER,
    angles={
        "spine":       88,
        "chest":       86,
        "neck":        88,
        "head":        88,
        "l_shoulder":  155,
        "r_shoulder":  25,
        # Both arms raised high, crossed
        "l_upper_arm": 60,
        "l_forearm":   110,
        "l_hand":      108,
        "r_upper_arm": 115,
        "r_forearm":   75,
        "r_hand":      70,
        "l_thigh":     -76,
        "r_thigh":     -100,
        "l_shin":      -80,
        "r_shin":      -104,
        "l_foot":      15,
        "r_foot":      -17,
    }
)

LOW_BLOCK = Pose(
    name="low_block",
    root_pos=HIP_CENTER,
    angles={
        "spine":       86,
        "chest":       84,
        "neck":        87,
        "head":        87,
        "l_shoulder":  155,
        "r_shoulder":  25,
        # One arm sweeping down to block low kick
        "l_upper_arm": -30,
        "l_forearm":   -45,
        "l_hand":      -50,
        "r_upper_arm": 140,
        "r_forearm":   95,
        "r_hand":      90,
        "l_thigh":     -75,
        "r_thigh":     -102,
        "l_shin":      -80,
        "r_shin":      -105,
        "l_foot":      16,
        "r_foot":      -18,
    }
)


# ═══════════════════════════════════════════════════════════════════════════
# FOOTWORK — STEP FORWARD / BACK
# ═══════════════════════════════════════════════════════════════════════════

STEP_FORWARD_MID = Pose(
    name="step_forward_mid",
    root_pos=(420, 440),
    angles={
        "spine":       84,
        "chest":       82,
        "neck":        86,
        "head":        86,
        "l_shoulder":  150,
        "r_shoulder":  28,
        "l_upper_arm": 20,
        "l_forearm":   92,
        "l_hand":      88,
        "r_upper_arm": 145,
        "r_forearm":   92,
        "r_hand":      88,
        # Walking gait — left forward, right back
        "l_thigh":     -60,
        "l_shin":      -70,
        "l_foot":      10,
        "r_thigh":     -115,
        "r_shin":      -100,
        "r_foot":      -5,
    }
)


# ═══════════════════════════════════════════════════════════════════════════
# KNEE STRIKE
# ═══════════════════════════════════════════════════════════════════════════

KNEE_CHAMBER = Pose(
    name="knee_chamber",
    root_pos=HIP_LOW,
    angles={
        "spine":       80,
        "chest":       78,
        "neck":        82,
        "head":        82,
        "l_shoulder":  148,
        "r_shoulder":  30,
        # Grab/clinch arms
        "l_upper_arm": 50,
        "l_forearm":   100,
        "l_hand":      98,
        "r_upper_arm": 125,
        "r_forearm":   100,
        "r_hand":      98,
        "l_thigh":     -82,
        "l_shin":      -88,
        "l_foot":      2,
        # Right knee RAISING hard
        "r_thigh":     40,
        "r_shin":      -10,
        "r_foot":      -50,
    }
)

KNEE_STRIKE = Pose(
    name="knee_strike",
    root_pos=HIP_LOW,
    angles={
        "spine":       72,
        "chest":       68,
        "neck":        74,
        "head":        74,
        "l_shoulder":  145,
        "r_shoulder":  33,
        "l_upper_arm": 45,
        "l_forearm":   98,
        "l_hand":      96,
        "r_upper_arm": 128,
        "r_forearm":   98,
        "r_hand":      96,
        "l_thigh":     -80,
        "l_shin":      -86,
        "l_foot":      4,
        # Knee PEAK impact — thigh near horizontal
        "r_thigh":     65,
        "r_shin":      20,
        "r_foot":      -30,
    }
)


# ═══════════════════════════════════════════════════════════════════════════
# UPPERCUT
# ═══════════════════════════════════════════════════════════════════════════

UPPERCUT_DIP = Pose(
    name="uppercut_dip",
    root_pos=(400, 460),
    angles={
        "spine":       72,
        "chest":       68,
        "neck":        74,
        "head":        74,
        "l_shoulder":  155,
        "r_shoulder":  20,
        "l_upper_arm": 20,
        "l_forearm":   90,
        "l_hand":      88,
        # Right arm loading LOW for uppercut
        "r_upper_arm": -60,
        "r_forearm":   -20,
        "r_hand":      -15,
        "l_thigh":     -65,
        "r_thigh":     -115,
        "l_shin":      -60,
        "r_shin":      -110,
        "l_foot":      20,
        "r_foot":      -22,
    }
)

UPPERCUT_EXTEND = Pose(
    name="uppercut_extend",
    root_pos=HIP_FORWARD,
    angles={
        "spine":       88,
        "chest":       90,
        "neck":        90,
        "head":        90,
        "l_shoulder":  148,
        "r_shoulder":  25,
        "l_upper_arm": 25,
        "l_forearm":   92,
        "l_hand":      90,
        # UPPERCUT — right fist driving UPWARD
        "r_upper_arm": 75,
        "r_forearm":   110,
        "r_hand":      100,
        "l_thigh":     -72,
        "r_thigh":     -108,
        "l_shin":      -77,
        "r_shin":      -111,
        "l_foot":      18,
        "r_foot":      -20,
    }
)

UPPERCUT_RECOIL = Pose(
    name="uppercut_recoil",
    root_pos=HIP_CENTER,
    angles={
        "spine":       84,
        "chest":       82,
        "neck":        85,
        "head":        85,
        "l_shoulder":  150,
        "r_shoulder":  28,
        "l_upper_arm": 22,
        "l_forearm":   91,
        "l_hand":      88,
        "r_upper_arm": 130,
        "r_forearm":   90,
        "r_hand":      88,
        "l_thigh":     -74,
        "r_thigh":     -103,
        "l_shin":      -79,
        "r_shin":      -106,
        "l_foot":      17,
        "r_foot":      -19,
    }
)


# ═══════════════════════════════════════════════════════════════════════════
# POSE REGISTRY — agent looks these up by name
# ═══════════════════════════════════════════════════════════════════════════

ALL_POSES = {
    "rest_stance":      REST_STANCE,
    "guard_stance":     GUARD_STANCE,
    "jab_windup":       JAB_WINDUP,
    "jab_extend":       JAB_EXTEND,
    "jab_recoil":       JAB_RECOIL,
    "cross_windup":     CROSS_WINDUP,
    "cross_extend":     CROSS_EXTEND,
    "cross_recoil":     CROSS_RECOIL,
    "kick_chamber":     KICK_CHAMBER,
    "kick_extend":      KICK_EXTEND,
    "kick_recoil":      KICK_RECOIL,
    "kick_land":        KICK_LAND,
    "elbow_windup":     ELBOW_WINDUP,
    "elbow_strike":     ELBOW_STRIKE,
    "elbow_recoil":     ELBOW_RECOIL,
    "high_block":       HIGH_BLOCK,
    "low_block":        LOW_BLOCK,
    "step_forward_mid": STEP_FORWARD_MID,
    "knee_chamber":     KNEE_CHAMBER,
    "knee_strike":      KNEE_STRIKE,
    "uppercut_dip":     UPPERCUT_DIP,
    "uppercut_extend":  UPPERCUT_EXTEND,
    "uppercut_recoil":  UPPERCUT_RECOIL,
}


# ═══════════════════════════════════════════════════════════════════════════
# ACTION SEQUENCES — each action is a list of (pose_name, frame_count, easing)
# frame_count = number of frames to interpolate INTO this pose
# easing = how to interpolate: 'linear','ease_in','ease_out','ease_in_out','bounce'
# ═══════════════════════════════════════════════════════════════════════════

ACTION_SEQUENCES = {
    "jab": [
        ("guard_stance",     4,  "ease_out"),
        ("jab_windup",       3,  "ease_in"),
        ("jab_extend",       4,  "ease_in_out"),
        ("jab_recoil",       4,  "ease_out"),
        ("guard_stance",     5,  "ease_in_out"),
    ],
    "cross": [
        ("guard_stance",     4,  "ease_out"),
        ("cross_windup",     4,  "ease_in"),
        ("cross_extend",     5,  "bounce"),
        ("cross_recoil",     4,  "ease_out"),
        ("guard_stance",     5,  "ease_in_out"),
    ],
    "jab_cross": [
        ("guard_stance",     3,  "ease_out"),
        ("jab_windup",       2,  "ease_in"),
        ("jab_extend",       3,  "bounce"),
        ("jab_recoil",       3,  "ease_out"),
        ("cross_windup",     2,  "ease_in"),
        ("cross_extend",     4,  "bounce"),
        ("cross_recoil",     4,  "ease_out"),
        ("guard_stance",     5,  "ease_in_out"),
    ],
    "roundhouse_kick": [
        ("guard_stance",     4,  "ease_out"),
        ("step_forward_mid", 4,  "ease_in_out"),
        ("kick_chamber",     5,  "ease_in"),
        ("kick_extend",      5,  "bounce"),
        ("kick_recoil",      4,  "ease_out"),
        ("kick_land",        5,  "ease_in_out"),
        ("guard_stance",     5,  "ease_in_out"),
    ],
    "elbow_strike": [
        ("guard_stance",     4,  "ease_out"),
        ("elbow_windup",     4,  "ease_in"),
        ("elbow_strike",     4,  "bounce"),
        ("elbow_recoil",     4,  "ease_out"),
        ("guard_stance",     5,  "ease_in_out"),
    ],
    "knee_strike": [
        ("guard_stance",     4,  "ease_out"),
        ("step_forward_mid", 3,  "ease_in_out"),
        ("knee_chamber",     5,  "ease_in"),
        ("knee_strike",      5,  "bounce"),
        ("kick_recoil",      4,  "ease_out"),
        ("guard_stance",     6,  "ease_in_out"),
    ],
    "uppercut": [
        ("guard_stance",     4,  "ease_out"),
        ("cross_windup",     3,  "ease_in"),
        ("uppercut_dip",     4,  "ease_in"),
        ("uppercut_extend",  5,  "bounce"),
        ("uppercut_recoil",  4,  "ease_out"),
        ("guard_stance",     5,  "ease_in_out"),
    ],
    "high_block": [
        ("guard_stance",     3,  "ease_out"),
        ("high_block",       6,  "ease_in"),
        ("guard_stance",     7,  "ease_in_out"),
    ],
    "low_block": [
        ("guard_stance",     3,  "ease_out"),
        ("low_block",        6,  "ease_in"),
        ("guard_stance",     7,  "ease_in_out"),
    ],
    "combo_jab_cross_kick": [
        ("guard_stance",     3,  "ease_out"),
        ("jab_windup",       2,  "ease_in"),
        ("jab_extend",       3,  "bounce"),
        ("jab_recoil",       2,  "ease_out"),
        ("cross_windup",     2,  "ease_in"),
        ("cross_extend",     3,  "bounce"),
        ("cross_recoil",     2,  "ease_out"),
        ("kick_chamber",     4,  "ease_in"),
        ("kick_extend",      4,  "bounce"),
        ("kick_recoil",      3,  "ease_out"),
        ("kick_land",        4,  "ease_in_out"),
        ("guard_stance",     5,  "ease_in_out"),
    ],
    "rest": [
        ("guard_stance",     6,  "ease_in_out"),
        ("rest_stance",      12, "ease_in_out"),
    ],
}
