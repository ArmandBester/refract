from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.stats.power_anova import PowerAnovaParams, compute_power_anova


def test_invalid_both_none_raises() -> None:
    with pytest.raises(ValueError):
        compute_power_anova(PowerAnovaParams(groups=3, effect_size=0.5))


def test_invalid_both_provided_raises() -> None:
    with pytest.raises(ValueError):
        compute_power_anova(PowerAnovaParams(groups=3, effect_size=0.5, n=10, power=0.8))


def test_invalid_groups_raises() -> None:
    with pytest.raises(ValidationError):
        PowerAnovaParams(groups=1, effect_size=0.5, n=10)


def test_checks_and_summary_present() -> None:
    result = compute_power_anova(PowerAnovaParams(groups=3, effect_size=0.5, n=10))
    assert len(result.checks) > 0
    assert result.summary != ""
