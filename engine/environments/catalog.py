"""Reusable, extensible 3D environment / location catalog for Remotion/Three.js.

Every location defines geometry dimensions, materials, practical light anchors,
interaction points (doors, buttons, desks, lamps), and floor height — NOT one
hardcoded corridor template. New locations can be registered without modifying
engine core or renderer code.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class PracticalAnchor:
    """Named physical light anchor inside a 3D environment."""

    anchor_id: str
    object_kind: str  # street_lamp | tv_screen | elevator_light | door_crack | desk_lamp | phone_screen
    position: tuple[float, float, float]
    target: tuple[float, float, float] = (0.0, 0.0, 0.0)
    color_temp_k: float = 4200.0
    intensity: float = 1.2


@dataclass
class InteractionPoint:
    """Named physical prop/surface characters can walk to or interact with."""

    point_id: str
    kind: str  # door | elevator_button | chair | desk | lamp | tree
    position: tuple[float, float, float]
    facing_angle_deg: float = 0.0
    label: str = ""


@dataclass
class EnvironmentSpec:
    """Complete parametric 3D environment blueprint consumed by Three.js/Remotion."""

    env_id: str
    name: str
    category: str  # interior | exterior | shaft
    dimensions_m: tuple[float, float, float]  # width, height, depth
    is_enclosed: bool = True
    ground_y: float = 0.0
    wall_color_hex: str = "#475569"
    floor_color_hex: str = "#1f2937"
    ceiling_color_hex: str = "#2b3648"
    accent_color_hex: str = "#68b8c4"
    roughness: float = 0.65
    metalness: float = 0.08
    fog_multiplier: float = 1.0
    practical_anchors: list[PracticalAnchor] = field(default_factory=list)
    interaction_points: list[InteractionPoint] = field(default_factory=list)
    props: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_ENV_REGISTRY: dict[str, EnvironmentSpec] = {}


def register_environment(spec: EnvironmentSpec) -> None:
    _ENV_REGISTRY[spec.env_id] = spec


def get_environment(env_id: str) -> EnvironmentSpec:
    if env_id not in _ENV_REGISTRY:
        raise KeyError(f"Unknown environment: {env_id!r}. Available: {sorted(_ENV_REGISTRY)}")
    return _ENV_REGISTRY[env_id]


def list_environments() -> list[EnvironmentSpec]:
    return [_ENV_REGISTRY[k] for k in sorted(_ENV_REGISTRY)]


register_environment(
    EnvironmentSpec(
        env_id="apartment_corridor",
        name="Apartment Corridor",
        category="interior",
        dimensions_m=(3.6, 3.0, 12.0),
        wall_color_hex="#46556b",
        floor_color_hex="#26303d",
        ceiling_color_hex="#334155",
        accent_color_hex="#d8b982",
        roughness=0.68,
        practical_anchors=[
            PracticalAnchor("overhead_1", "elevator_light", (0.0, 2.8, -1.5), (0.0, 0.0, -1.5), 4400.0, 1.3),
            PracticalAnchor("door_crack", "door_crack", (0.0, 1.4, -5.6), (0.0, 0.6, 1.5), 7400.0, 1.8),
        ],
        interaction_points=[
            InteractionPoint("door_6b", "door", (0.0, 0.0, -5.8), 0.0, "6B"),
            InteractionPoint("elev_btn", "elevator_button", (1.25, 1.15, -4.6), 270.0, "6"),
        ],
        props=[
            {"kind": "baseboard", "y": 0.08},
            {"kind": "door_frame", "x": 0.0, "z": -5.8, "label": "6B"},
            {"kind": "wall_sconce", "x": -1.65, "y": 1.9, "z": -1.2},
            {"kind": "wall_sconce", "x": 1.65, "y": 1.9, "z": -1.2},
            {"kind": "mat", "x": 0.0, "z": -5.1, "w": 1.1, "d": 0.6},
        ],
    )
)

register_environment(
    EnvironmentSpec(
        env_id="elevator_interior",
        name="Elevator Interior",
        category="shaft",
        dimensions_m=(2.1, 2.6, 2.2),
        wall_color_hex="#5c6670",
        floor_color_hex="#2b3038",
        ceiling_color_hex="#404852",
        accent_color_hex="#e6c87a",
        roughness=0.38,
        metalness=0.58,
        fog_multiplier=0.55,
        practical_anchors=[
            PracticalAnchor("cab_ceiling", "elevator_light", (0.0, 2.45, 0.0), (0.0, 0.0, 0.0), 5600.0, 1.5),
            PracticalAnchor("panel_glow", "button_panel", (0.95, 1.25, -0.5), (0.0, 1.1, 0.0), 3600.0, 0.8),
        ],
        interaction_points=[
            InteractionPoint("floor_panel", "elevator_button", (0.95, 1.2, -0.5), 270.0, "1-7"),
            InteractionPoint("cab_door", "door", (0.0, 0.0, -1.05), 0.0, "CAB"),
        ],
        props=[
            {"kind": "handrail", "y": 0.95},
            {"kind": "button_panel", "x": 0.98, "y": 1.25, "z": -0.45},
            {"kind": "floor_indicator", "x": 0.0, "y": 2.15, "z": -1.02, "label": "6"},
        ],
    )
)

register_environment(
    EnvironmentSpec(
        env_id="apartment_room",
        name="Apartment Room",
        category="interior",
        dimensions_m=(5.2, 2.9, 5.6),
        wall_color_hex="#686058",
        floor_color_hex="#4a392c",
        ceiling_color_hex="#58524a",
        accent_color_hex="#d99a5e",
        roughness=0.78,
        practical_anchors=[
            PracticalAnchor("tv_glow", "tv_screen", (0.0, 1.0, -2.5), (0.0, 1.0, 0.8), 7800.0, 1.2),
            PracticalAnchor("desk_lamp", "desk_lamp", (-1.8, 1.15, -1.2), (-1.2, 0.4, -0.8), 3100.0, 1.1),
        ],
        interaction_points=[
            InteractionPoint("sofa", "chair", (0.0, 0.0, 0.8), 180.0, "Sofa"),
            InteractionPoint("room_door", "door", (2.4, 0.0, 1.2), 270.0, "Exit"),
        ],
        props=[
            {"kind": "sofa", "x": 0.0, "z": 0.8},
            {"kind": "tv_stand", "x": 0.0, "z": -2.4},
            {"kind": "rug", "x": 0.0, "z": -0.6, "w": 2.6, "d": 1.8},
        ],
    )
)

register_environment(
    EnvironmentSpec(
        env_id="street",
        name="City Street (Night/Day)",
        category="exterior",
        dimensions_m=(14.0, 12.0, 28.0),
        is_enclosed=False,
        wall_color_hex="#334155",
        floor_color_hex="#232830",
        ceiling_color_hex="#182235",
        accent_color_hex="#ffd28a",
        roughness=0.52,
        fog_multiplier=1.35,
        practical_anchors=[
            PracticalAnchor("lamp_left", "street_lamp", (-3.2, 4.6, -2.5), (-1.5, 0.0, -2.5), 3200.0, 2.2),
            PracticalAnchor("lamp_right", "street_lamp", (3.2, 4.6, -8.5), (1.5, 0.0, -8.5), 3200.0, 1.8),
        ],
        interaction_points=[
            InteractionPoint("apt_entrance", "door", (4.5, 0.0, -4.0), 270.0, "Entrance"),
        ],
        props=[
            {"kind": "street_lamp", "x": -3.2, "z": -2.5},
            {"kind": "street_lamp", "x": 3.2, "z": -8.5},
            {"kind": "building", "x": -6.5, "z": -5.0, "w": 4.0, "h": 9.0, "d": 10.0},
            {"kind": "building", "x": 6.5, "z": -5.0, "w": 4.0, "h": 11.0, "d": 10.0},
        ],
    )
)

register_environment(
    EnvironmentSpec(
        env_id="basement",
        name="Basement",
        category="interior",
        dimensions_m=(6.0, 2.6, 8.0),
        wall_color_hex="#3f434a",
        floor_color_hex="#26282e",
        ceiling_color_hex="#2c2f36",
        accent_color_hex="#a68a5c",
        roughness=0.86,
        fog_multiplier=1.25,
        practical_anchors=[
            PracticalAnchor("bulb_1", "elevator_light", (0.0, 2.35, -0.8), (0.0, 0.0, -0.8), 3000.0, 1.2),
        ],
        interaction_points=[
            InteractionPoint("fuse_box", "elevator_button", (-2.85, 1.35, -1.5), 90.0, "Fuse"),
        ],
        props=[
            {"kind": "pipe", "y": 2.45},
            {"kind": "crate", "x": -2.0, "z": -2.8},
            {"kind": "crate", "x": 1.9, "z": -3.2},
        ],
    )
)

register_environment(
    EnvironmentSpec(
        env_id="office",
        name="Office",
        category="interior",
        dimensions_m=(7.0, 3.0, 8.0),
        wall_color_hex="#9aa4b2",
        floor_color_hex="#47505c",
        ceiling_color_hex="#b0b8c4",
        accent_color_hex="#4f8cc9",
        roughness=0.58,
        practical_anchors=[
            PracticalAnchor("panel_a", "elevator_light", (0.0, 2.85, -1.0), (0.0, 0.0, -1.0), 5400.0, 1.5),
            PracticalAnchor("monitor_glow", "tv_screen", (0.8, 1.1, -1.8), (0.2, 1.1, 0.0), 6800.0, 0.9),
        ],
        interaction_points=[
            InteractionPoint("desk", "desk", (0.8, 0.0, -1.8), 0.0, "Desk"),
        ],
        props=[
            {"kind": "desk", "x": 0.8, "z": -1.8},
            {"kind": "chair", "x": 0.8, "z": -1.0},
        ],
    )
)

register_environment(
    EnvironmentSpec(
        env_id="forest",
        name="Forest Clearing",
        category="exterior",
        dimensions_m=(20.0, 14.0, 24.0),
        is_enclosed=False,
        wall_color_hex="#2d4a36",
        floor_color_hex="#2a3824",
        ceiling_color_hex="#1c2f3b",
        accent_color_hex="#a7e0b5",
        roughness=0.90,
        fog_multiplier=1.50,
        practical_anchors=[
            PracticalAnchor("moon_shaft", "street_lamp", (-4.0, 9.0, -6.0), (0.0, 0.0, 0.0), 7200.0, 1.4),
        ],
        interaction_points=[
            InteractionPoint("clearing_center", "lamp", (0.0, 0.0, -1.5), 0.0, "Center"),
        ],
        props=[
            {"kind": "tree", "x": -3.2, "z": -3.8},
            {"kind": "tree", "x": 3.0, "z": -4.5},
            {"kind": "tree", "x": -5.0, "z": -7.5},
            {"kind": "tree", "x": 4.8, "z": -8.0},
        ],
    )
)

register_environment(
    EnvironmentSpec(
        env_id="generic_interior",
        name="Generic Interior",
        category="interior",
        dimensions_m=(6.0, 3.0, 7.0),
        wall_color_hex="#5b6472",
        floor_color_hex="#333b47",
        ceiling_color_hex="#47505e",
        accent_color_hex="#7ea6cc",
        roughness=0.70,
        practical_anchors=[
            PracticalAnchor("key_overhead", "elevator_light", (0.0, 2.8, 0.0), (0.0, 0.0, 0.0), 4800.0, 1.3),
        ],
        interaction_points=[
            InteractionPoint("center", "door", (0.0, 0.0, -3.2), 0.0, "Door"),
        ],
        props=[
            {"kind": "baseboard", "y": 0.08},
            {"kind": "door_frame", "x": 0.0, "z": -3.4, "label": "01"},
        ],
    )
)
