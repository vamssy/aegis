"""Shared enums and constants."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal


class ClaimType(StrEnum):
    CLOSE_VS_REFERENCE = "CLOSE_VS_REFERENCE"
    TOUCH_WITHIN_HORIZON = "TOUCH_WITHIN_HORIZON"


class Outcome(StrEnum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    VOID = "VOID"


class Stage(StrEnum):
    PROPOSE = "propose"
    REBUT = "rebut"
    REVISE = "revise"
    CRITIQUE = "critique"
    ALIGN = "align"
    SYNTHESIZE = "synthesize"
    NARRATIVE = "narrative"
    REFLECT = "reflect"
    EVOLVE = "evolve"


Direction = Literal["above", "below"]

ANALYST_IDS: tuple[str, ...] = ("technical", "fundamental", "sentiment")
HOUSE_ID = "house"
CRITIC_ID = "critic"
ALL_AGENT_IDS: tuple[str, ...] = (*ANALYST_IDS, HOUSE_ID, CRITIC_ID)

ALLOWED_HORIZONS: tuple[int, ...] = (3, 5, 10, 21)
P_MIN = 0.05
P_MAX = 0.95

# FR-SYNTH-2 tie-break: the canonical claim
CANONICAL_HORIZON = 5
CANONICAL_THRESHOLD_PCT = 2.0

LIVE_EXPERIMENT_ID = "live"

AGENT_DISPLAY_NAMES: dict[str, str] = {
    "technical": "Graham",
    "fundamental": "Buffett",
    "sentiment": "Lynch",
    "house": "Dalio",
    "critic": "Critic",
}
