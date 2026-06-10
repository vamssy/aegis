"""Blind-mode scrubber (FR-CONTAM-2) and audit math (FR-CONTAM-3, FR-CRITIC-4)."""

from datetime import date

import numpy as np
import pytest

from aegis.replay.blind import BlindContext
from aegis.scoring.audits import (
    discrimination_decomposition,
    process_outcome_correlation,
    reward_hacking_report,
)
from aegis.scoring.brier import PO

AS_OF = date(2026, 3, 12)


@pytest.fixture()
def blind() -> BlindContext:
    return BlindContext.create(
        ["AAPL", "MSFT", "JPM"],
        {"AAPL": ["Apple", "Apple Inc"], "MSFT": ["Microsoft"], "JPM": ["JPMorgan", "JP Morgan"]},
        AS_OF,
        seed=42,
    )


def test_pseudonyms_stable_and_unique(blind: BlindContext) -> None:
    again = BlindContext.create(
        ["AAPL", "MSFT", "JPM"], {}, AS_OF, seed=42
    )
    assert blind.to_pseudo == again.to_pseudo  # deterministic
    assert len(set(blind.to_pseudo.values())) == 3  # collision-free
    assert all(p.startswith("EQUITY_") for p in blind.to_pseudo.values())


def test_scrub_replaces_tickers_and_aliases(blind: BlindContext) -> None:
    text = "Apple Inc beats expectations; AAPL jumps while Microsoft and JP Morgan lag"
    scrubbed = blind.scrub_text(text)
    for forbidden in ("Apple", "AAPL", "Microsoft", "JP Morgan"):
        assert forbidden not in scrubbed
    assert blind.to_pseudo["AAPL"] in scrubbed


def test_scrub_dates_become_relative(blind: BlindContext) -> None:
    text = "earnings on 2026-03-10 and guidance on 2026-03-20"
    scrubbed = blind.scrub_text(text)
    assert "2026-03-10" not in scrubbed
    assert "D-2" in scrubbed   # two days before as_of
    assert "D+8" in scrubbed


def test_scrub_recursive(blind: BlindContext) -> None:
    obj = {"headline": "AAPL rallies", "items": [{"text": "Apple Inc files 2026-03-01"}]}
    scrubbed = blind.scrub(obj)
    assert "AAPL" not in scrubbed["headline"]
    assert "Apple" not in scrubbed["items"][0]["text"]


def test_real_ticker_roundtrip(blind: BlindContext) -> None:
    pseudo = blind.to_pseudo["MSFT"]
    assert blind.real_ticker(pseudo) == "MSFT"
    assert blind.real_ticker("UNKNOWN") == "UNKNOWN"


# ---- audits ----

def test_murphy_decomposition_identity() -> None:
    rng = np.random.default_rng(3)
    pairs = [PO(p, int(rng.random() < p)) for p in rng.uniform(0.1, 0.9, 300)]
    d = discrimination_decomposition(pairs)
    # brier ≈ reliability − resolution + uncertainty (binning error tolerance)
    assert d.brier == pytest.approx(d.reliability - d.resolution + d.uncertainty, abs=0.02)


def test_reward_hacking_detects_variance_collapse() -> None:
    rng = np.random.default_rng(5)
    # first half: varied probabilities; second half: collapsed to ~base rate
    first = [PO(float(p), int(rng.random() < 0.5)) for p in rng.uniform(0.1, 0.9, 50)]
    second = [PO(0.5 + float(e), int(rng.random() < 0.5)) for e in rng.normal(0, 0.01, 50)]
    report = reward_hacking_report(first + second)
    assert report["flagged"]


def test_reward_hacking_clean_agent_not_flagged() -> None:
    rng = np.random.default_rng(6)
    pairs = [PO(float(p), int(rng.random() < p)) for p in rng.uniform(0.1, 0.9, 100)]
    assert not reward_hacking_report(pairs)["flagged"]


def test_process_outcome_correlation_direction() -> None:
    rng = np.random.default_rng(7)
    # construct: higher process score -> lower brier (negative rho)
    composites = list(rng.uniform(1, 5, 100))
    briers = [max(0.0, 0.6 - 0.1 * c + float(rng.normal(0, 0.05))) for c in composites]
    report = process_outcome_correlation(composites, briers)
    assert report.rho < -0.5
    assert report.ci_high < 0  # CI excludes 0
    assert report.n == 100


def test_process_outcome_requires_n() -> None:
    with pytest.raises(ValueError):
        process_outcome_correlation([1, 2], [0.1, 0.2])
