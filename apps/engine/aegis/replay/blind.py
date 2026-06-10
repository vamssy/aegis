"""Blind mode (FR-CONTAM-2): pseudonymize tickers (AAPL → EQUITY_07), scrub
company names/aliases from text, and replace absolute dates with relative day
offsets — quantifying training-data contamination by comparing blind vs named
replays on the same window. The ledger always stores REAL tickers; scrubbing
happens only at the agent-facing boundary (tool results + stage payloads)."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date
from typing import Any

_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")


def _pseudonym(ticker: str, seed: int) -> str:
    h = hashlib.sha256(f"{seed}|{ticker}".encode()).hexdigest()
    return f"EQUITY_{int(h[:4], 16) % 100:02d}"


@dataclass(frozen=True)
class BlindContext:
    as_of: date
    to_pseudo: dict[str, str]  # real -> EQUITY_xx
    to_real: dict[str, str]
    alias_patterns: tuple[tuple[re.Pattern[str], str], ...]

    @classmethod
    def create(
        cls,
        universe: list[str],
        aliases: dict[str, list[str]],
        as_of: date,
        seed: int = 42,
    ) -> BlindContext:
        to_pseudo: dict[str, str] = {}
        used: set[str] = set()
        for ticker in sorted(universe):
            pseudo = _pseudonym(ticker, seed)
            bump = 0
            while pseudo in used:  # collision: bump deterministically
                bump += 1
                pseudo = _pseudonym(f"{ticker}#{bump}", seed)
            used.add(pseudo)
            to_pseudo[ticker] = pseudo
        patterns: list[tuple[re.Pattern[str], str]] = []
        for ticker in sorted(universe, key=len, reverse=True):
            pseudo = to_pseudo[ticker]
            names = [ticker, *aliases.get(ticker, [])]
            for name in sorted(names, key=len, reverse=True):
                patterns.append(
                    (re.compile(rf"\b{re.escape(name)}\b", re.IGNORECASE), pseudo)
                )
        return cls(
            as_of=as_of,
            to_pseudo=to_pseudo,
            to_real={v: k for k, v in to_pseudo.items()},
            alias_patterns=tuple(patterns),
        )

    def real_ticker(self, maybe_pseudo: str) -> str:
        return self.to_real.get(maybe_pseudo, maybe_pseudo)

    def scrub_text(self, text: str) -> str:
        for pattern, pseudo in self.alias_patterns:
            text = pattern.sub(pseudo, text)

        def _relative(m: re.Match[str]) -> str:
            try:
                d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                return "[date]"
            return f"D{(d - self.as_of).days:+d}"

        return _ISO_DATE.sub(_relative, text)

    def scrub(self, obj: Any) -> Any:
        """Recursive scrub of any JSON-shaped object."""
        if isinstance(obj, str):
            return self.scrub_text(obj)
        if isinstance(obj, dict):
            return {k: self.scrub(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.scrub(v) for v in obj]
        return obj

    def scrub_json_payload(self, payload: str) -> str:
        return json.dumps(self.scrub(json.loads(payload)))
