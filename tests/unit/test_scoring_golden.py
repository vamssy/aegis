"""Golden test vectors for the scoring engine (PRD §13 — hand-computed)."""

import numpy as np
import pandas as pd
import pytest

from aegis.core.types import ClaimType
from aegis.debate.schemas import ClaimSpec
from aegis.scoring.baselines import (
    BaseRateTable,
    base_rate_brier,
    coin_flip_brier,
    compute_base_rate_table,
)
from aegis.scoring.bootstrap import bootstrap_ci
from aegis.scoring.brier import PO, brier, log_loss, mean_brier, skill_score
from aegis.scoring.calibration import calibration_bins, ece
from aegis.scoring.windows import improvement_headline, rolling_series

# --- Brier goldens (§13) ---


def test_brier_goldens() -> None:
    assert brier(0.7, 1) == pytest.approx(0.09)
    assert brier(0.7, 0) == pytest.approx(0.49)
    assert brier(0.5, 1) == pytest.approx(0.25)
    assert brier(0.5, 0) == pytest.approx(0.25)
    assert brier(0.95, 0) == pytest.approx(0.9025)


def test_appendix_b_cross_checks() -> None:
    # Sana p=0.61 resolved FALSE -> B=0.3721 (PRD prints 0.372)
    assert brier(0.61, 0) == pytest.approx(0.3721)
    # House p=0.41 resolved FALSE -> B=0.1681 (PRD prints 0.168)
    assert brier(0.41, 0) == pytest.approx(0.1681)
    # Tessa's below-claim p=0.62 FALSE -> B=0.3844 (PRD prints 0.384)
    assert brier(0.62, 0) == pytest.approx(0.3844)


def test_log_loss_goldens() -> None:
    assert log_loss(0.7, 1) == pytest.approx(0.3566749, abs=1e-6)  # PRD's 0.35667
    # finite at the probability clamps (FR-PRED-3)
    assert log_loss(0.05, 1) == pytest.approx(2.9957323, abs=1e-6)
    assert log_loss(0.95, 0) == pytest.approx(2.9957323, abs=1e-6)


def test_skill_score() -> None:
    assert skill_score(0.20, 0.25) == pytest.approx(0.2)
    assert skill_score(0.25, 0.25) == pytest.approx(0.0)
    assert skill_score(0.30, 0.25) == pytest.approx(-0.2)


# --- Calibration goldens ---


def test_ece_four_prediction_fixture() -> None:
    # bin [0.65,0.75): conf 0.7, freq 0.5; bin [0.25,0.35): conf 0.3, freq 0.5
    pairs = [PO(0.7, 1), PO(0.7, 0), PO(0.3, 0), PO(0.3, 1)]
    assert ece(pairs) == pytest.approx(0.2)


def test_ece_perfectly_calibrated() -> None:
    # In each bin, empirical frequency equals mean confidence exactly.
    pairs = (
        [PO(0.8, 1)] * 4
        + [PO(0.8, 0)] * 1  # conf .8, freq .8
        + [PO(0.5, 1)] * 1
        + [PO(0.5, 0)] * 1  # conf .5, freq .5
    )
    assert ece(pairs) == pytest.approx(0.0)


def test_calibration_bins_structure() -> None:
    pairs = [PO(0.7, 1), PO(0.7, 0), PO(0.3, 0), PO(0.3, 1)]
    bins = calibration_bins(pairs)
    assert len(bins) == 9
    assert bins[0].lo == pytest.approx(0.05)
    assert bins[-1].hi == pytest.approx(0.95)
    populated = [b for b in bins if b.n > 0]
    assert len(populated) == 2
    assert all(b.n == 2 for b in populated)
    empty = [b for b in bins if b.n == 0]
    assert all(b.mean_confidence is None for b in empty)


def test_last_bin_inclusive_of_p_max() -> None:
    bins = calibration_bins([PO(0.95, 1)])
    assert bins[-1].n == 1


# --- Windows + improvement ---


def test_rolling_series_count_based() -> None:
    pairs = [PO(0.6, 1)] * 30 + [PO(0.9, 1)] * 5
    series = rolling_series(pairs, window=30)
    assert len(series) == 6  # one at index 29, then one per additional pair
    assert series[0].brier == pytest.approx(brier(0.6, 1))
    # last window: 25 × B(0.6,1)=0.16 + 5 × B(0.9,1)=0.01
    assert series[-1].brier == pytest.approx((25 * 0.16 + 5 * 0.01) / 30)


def test_rolling_series_insufficient() -> None:
    assert rolling_series([PO(0.6, 1)] * 29, window=30) == []


def test_improvement_headline_improving() -> None:
    rng = np.random.default_rng(42)
    # first 30: badly wrong (p=0.8, o=0 -> B=0.64); last 30: well calibrated
    pairs = [PO(0.8, 0)] * 30 + [PO(0.6, 1)] * 30
    report = improvement_headline(pairs, window=30, rng=rng)
    assert report is not None
    assert report.brier_first == pytest.approx(0.64)
    assert report.brier_latest == pytest.approx(0.16)
    assert report.delta_pct == pytest.approx(0.75)
    assert report.significant  # degenerate windows -> CI collapses at 0.75 > 0


def test_improvement_headline_no_effect_ci_straddles_zero() -> None:
    rng = np.random.default_rng(7)
    flat = [PO(0.6, 1 if i % 2 else 0) for i in range(80)]
    report = improvement_headline(flat, window=30, rng=rng)
    assert report is not None
    assert report.ci_low < 0 < report.ci_high
    assert not report.significant  # "claim improvement only if CI excludes 0"


def test_improvement_headline_requires_two_windows() -> None:
    assert improvement_headline([PO(0.6, 1)] * 59, window=30) is None


def test_bootstrap_ci_reproducible() -> None:
    values = [0.1, 0.2, 0.3, 0.4, 0.5]
    a = bootstrap_ci(values, rng=np.random.default_rng(42))
    b = bootstrap_ci(values, rng=np.random.default_rng(42))
    assert a == b
    lo, hi = a
    assert lo <= np.mean(values) <= hi


# --- Baselines ---


def test_coin_flip_brier_is_quarter() -> None:
    assert coin_flip_brier([PO(0.9, 1), PO(0.1, 0), PO(0.7, 0)]) == pytest.approx(0.25)


def _trend_series(n: int = 40, step: float = 1.0) -> pd.Series:
    # strictly rising: close[t] = 100 + t
    return pd.Series([100.0 + i * step for i in range(n)])


def test_base_rate_table_hand_countable() -> None:
    # Rising 1/day from 100: claim "above +2% in 5 trading days" is TRUE iff
    # close[t+5] > close[t] * 1.02  <=>  t+5 > 1.02t + 2  <=>  t < 150 — always true
    # for this 40-day series at small t... check by hand: t=0: 105 > 102 ✓;
    # t=34 (last anchor): 139 > 136.68 ✓ -> frequency 1.0
    claim = ClaimSpec(
        claim_type=ClaimType.CLOSE_VS_REFERENCE,
        direction="above",
        threshold_pct=2.0,
        horizon_days=5,
    )
    table = compute_base_rate_table({"UP": _trend_series()}, [claim])
    assert table.rate_for(claim) == pytest.approx(1.0)
    # And the inverse claim is never true.
    below = ClaimSpec(
        claim_type=ClaimType.CLOSE_VS_REFERENCE,
        direction="below",
        threshold_pct=2.0,
        horizon_days=5,
    )
    table2 = compute_base_rate_table({"UP": _trend_series()}, [below])
    assert table2.rate_for(below) == pytest.approx(0.0)


def test_base_rate_touch_within_horizon() -> None:
    # flat series with one spike at index 10
    vals = [100.0] * 20
    vals[10] = 105.0
    series = pd.Series(vals)
    claim = ClaimSpec(
        claim_type=ClaimType.TOUCH_WITHIN_HORIZON,
        direction="above",
        threshold_pct=2.0,
        horizon_days=3,
    )
    # anchors t=0..16; touch TRUE iff window (t, t+3] contains index 10 -> t in {7,8,9}
    table = compute_base_rate_table({"X": series}, [claim])
    assert table.rate_for(claim) == pytest.approx(3 / 17)


def test_base_rate_brier_alignment() -> None:
    claim = ClaimSpec(
        claim_type=ClaimType.CLOSE_VS_REFERENCE,
        direction="above",
        threshold_pct=2.0,
        horizon_days=5,
    )
    table = BaseRateTable(
        rates={("CLOSE_VS_REFERENCE", "above", 2.0, 5): 0.6},
        n_observations={("CLOSE_VS_REFERENCE", "above", 2.0, 5): 100},
    )
    # two outcomes against q=0.6: (0.6-1)^2=0.16, (0.6-0)^2=0.36 -> mean 0.26
    assert base_rate_brier([1, 0], [claim, claim], table) == pytest.approx(0.26)


def test_base_rate_unknown_claim_falls_back_to_half() -> None:
    table = BaseRateTable(rates={}, n_observations={})
    claim = ClaimSpec(
        claim_type=ClaimType.CLOSE_VS_REFERENCE,
        direction="above",
        threshold_pct=9.9,
        horizon_days=21,
    )
    assert table.rate_for(claim) == 0.5


# --- Errors on empty sets ---


def test_empty_sets_raise() -> None:
    with pytest.raises(ValueError):
        mean_brier([])
    with pytest.raises(ValueError):
        ece([])
    with pytest.raises(ValueError):
        coin_flip_brier([])
