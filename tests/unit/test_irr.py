"""Internal rate of return over a complete sequence: unique, none and multiple roots."""

from __future__ import annotations

import pytest

from src.core.valuation.irr import internal_rate_of_return, net_present_value


class TestUniqueRoot:
    def test_one_period_loan(self):
        """-100 today, +110 in a year: the rate is exactly 10%."""
        result = internal_rate_of_return([-100.0, 110.0])
        assert result.status == "unique"
        assert result.rate == pytest.approx(0.10, abs=1e-12)
        assert result.sign_changes == 1

    def test_root_zeroes_the_net_present_value(self):
        flows = [-300.0, 50.0, 70.0, 95.0, 120.0, 150.0]
        result = internal_rate_of_return(flows)
        assert result.status == "unique"
        assert net_present_value(result.rate, flows) == pytest.approx(0.0, abs=1e-9)

    def test_negative_rate_when_the_investment_is_not_recovered(self):
        """-100 then +50 and +40: less comes back than went in, so the rate is negative."""
        result = internal_rate_of_return([-100.0, 50.0, 40.0])
        assert result.status == "unique"
        assert -0.99 < result.rate < 0

    def test_the_initial_investment_is_part_of_the_sequence(self):
        """Dropping period 0 leaves no sign change and therefore no rate."""
        assert internal_rate_of_return([50.0, 70.0, 95.0]).status == "none"

    def test_tangency_counts_as_one_root(self):
        """-1, +2, -1 touches zero at a rate of 0% without crossing: one root, not two."""
        result = internal_rate_of_return([-1.0, 2.0, -1.0])
        assert result.status == "unique"
        assert result.rate == pytest.approx(0.0, abs=1e-6)


class TestNoRoot:
    def test_flows_that_never_change_sign(self):
        result = internal_rate_of_return([100.0, 50.0, 25.0])
        assert (result.status, result.rate, result.roots, result.sign_changes) == ("none", None, (), 0)

    def test_sign_changes_without_a_real_root(self):
        """-1, +3, -3: the net present value is negative at every rate."""
        result = internal_rate_of_return([-1.0, 3.0, -3.0])
        assert result.status == "none"
        assert result.sign_changes == 2
        assert all(net_present_value(r, [-1.0, 3.0, -3.0]) < 0 for r in (-0.5, 0.0, 0.5, 2.0, 9.0))

    def test_root_outside_the_domain_is_not_admissible(self):
        """-1 then +20 has a rate of 1,900%, above the default upper bound of 1,000%."""
        assert internal_rate_of_return([-1.0, 20.0]).status == "none"
        wide = internal_rate_of_return([-1.0, 20.0], upper=30.0)
        assert wide.status == "unique" and wide.rate == pytest.approx(19.0)


class TestMultipleRoots:
    def test_two_roots_are_reported_and_none_is_chosen(self):
        """-100, +230, -132 is zero at both 10% and 20%."""
        result = internal_rate_of_return([-100.0, 230.0, -132.0])
        assert result.status == "multiple"
        assert result.rate is None
        assert result.roots == pytest.approx((0.10, 0.20), abs=1e-9)


class TestInputValidation:
    def test_a_single_flow_is_rejected(self):
        with pytest.raises(ValueError, match="at least two"):
            internal_rate_of_return([-100.0])

    def test_non_finite_flows_are_rejected(self):
        with pytest.raises(ValueError, match="finite"):
            internal_rate_of_return([-100.0, float("nan")])

    def test_domain_must_stay_above_minus_100_percent(self):
        with pytest.raises(ValueError, match="domain"):
            internal_rate_of_return([-100.0, 110.0], lower=-1.0)

    def test_net_present_value_rejects_a_rate_of_minus_100_percent(self):
        with pytest.raises(ValueError, match="greater than -100%"):
            net_present_value(-1.0, [-100.0, 110.0])
