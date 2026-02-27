from enum import Enum


class EngineKind(str, Enum):
    COURSED = "coursed"
    MODULAR = "modular"
    FALLBACK = "fallback"


class JointMode(str, Enum):
    UNIFORM = "uniform"


class RotationPolicy(str, Enum):
    ALLOW = "allow"
    FORBID = "forbid"
