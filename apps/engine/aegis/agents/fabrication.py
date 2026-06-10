"""Deterministic fabrication checker (FR-AGENT-5): flags any number in the
reasoning summary that does not trace to a tool output (with tolerance for
rounding). The flag is stored on the prediction and caps the Critic's
evidence_grounding score."""

from __future__ import annotations

import math
import re
from typing import Any

_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
# "RSI-14", "SMA-20": indicator names, not negative numbers
_INDICATOR_TOKEN = re.compile(r"[A-Za-z]+-\d+(?:\.\d+)?")

# Small counts ("3 of 5 signals") and common scale anchors are not "claims".
_IGNORED_MAGNITUDE = 10.0


def _collect_numbers(value: Any, acc: set[float]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        acc.add(float(value))
        return
    if isinstance(value, str):
        for m in _NUMBER.findall(value):
            acc.add(float(m))
        return
    if isinstance(value, dict):
        for v in value.values():
            _collect_numbers(v, acc)
        return
    if isinstance(value, (list, tuple)):
        for v in value:
            _collect_numbers(v, acc)


def _matches(candidate: float, known: set[float]) -> bool:
    for k in known:
        if candidate == k:
            return True
        # rounding tolerance: |a-b| small in absolute or relative terms
        if abs(candidate - k) <= 0.51:
            return True
        if k != 0 and abs(candidate - k) / abs(k) <= 0.005:
            return True
    return False


def check_fabrication(
    reasoning_summary: str,
    tool_outputs: dict[str, Any],
    allowed_extra: list[float] | None = None,
) -> tuple[bool, list[float]]:
    """Returns (fabrication_flag, offending_numbers).

    `allowed_extra` covers numbers legitimately introduced by the prediction
    itself (probability, threshold, horizon).
    """
    known: set[float] = set()
    _collect_numbers(tool_outputs, known)
    for extra in allowed_extra or []:
        known.add(float(extra))

    offenders: list[float] = []
    cleaned = _INDICATOR_TOKEN.sub(" ", reasoning_summary)
    for raw in _NUMBER.findall(cleaned):
        value = float(raw)
        if abs(value) <= _IGNORED_MAGNITUDE and value == int(value):
            continue  # small integer counts
        if math.isclose(value, 0.0):
            continue
        if not _matches(value, known):
            offenders.append(value)
    return (len(offenders) > 0, offenders)
