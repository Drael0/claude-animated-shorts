"""Reusable 3D environment and location catalog."""

from engine.environments.catalog import (
    EnvironmentSpec,
    InteractionPoint,
    PracticalAnchor,
    get_environment,
    list_environments,
    register_environment,
)

__all__ = [
    "EnvironmentSpec",
    "InteractionPoint",
    "PracticalAnchor",
    "get_environment",
    "list_environments",
    "register_environment",
]
