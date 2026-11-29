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


class TestRootsNearTheLowerBound:
    def test_root_near_minus_98_percent_is_found(self):
        """Near -100% the discounted terms are huge; the root must still be accepted.

        This sequence has two admissible rates, about -98.56% and +86.82%. An
        earlier residual threshold, absolute instead of relative to the size of
        the terms, dropped the first one and reported the second as unique.
        """
        flows = [47.89, -48.86, -0.69, -71.66, -77.82, -95.46, 1.39]
        result = internal_rate_of_return(flows)
        assert result.status == "multiple"
        assert result.roots == pytest.approx((-0.9856099728, 0.8682347181), abs=1e-8)


class TestAgainstBruteForceScan:
    def test_random_sequences_agree_with_a_sign_scan_of_the_net_present_value(self):
        """150 random sequences: same number of roots and same values as a dense scan plus bisection."""
        import numpy as np

        rng = np.random.default_rng(123)
        grid = np.concatenate([np.linspace(-0.99, 0.0, 20001), np.linspace(0.0, 10.0, 200001)[1:]])
        x = 1.0 / (1.0 + grid)
        for _ in range(150):
            n = int(rng.integers(2, 8))
            flows = [float(v) for v in np.round(rng.uniform(-100, 100, n), 2)]
            values = np.zeros_like(grid)
            for flow in flows[::-1]:
                values = values * x + flow
            expected = []
            for i in np.where(np.sign(values[:-1]) * np.sign(values[1:]) < 0)[0]:
                low, high = grid[i], grid[i + 1]
                f_low = net_present_value(low, flows)
                for _ in range(80):
                    mid = (low + high) / 2
                    f_mid = net_present_value(mid, flows)
                    if np.sign(f_mid) == np.sign(f_low):
                        low, f_low = mid, f_mid
                    else:
                        high = mid
                expected.append((low + high) / 2)
            result = internal_rate_of_return(flows)
            assert len(result.roots) == len(expected), flows
            assert list(result.roots) == pytest.approx(sorted(expected), abs=1e-6), flows


class TestNumericalResolutionAndRobustness:
    def test_value_within_rounding_of_zero_counts_as_a_root(self):
        """Documented resolution: a value that comes within 1e-9 (relative) of zero is a root.

        -1, 2 - 5e-15, -1 never reaches zero mathematically; in double precision it
        cannot be told apart from the tangency -1, 2, -1.
        """
        result = internal_rate_of_return([-1.0, 2.0 - 5e-15, -1.0])
        assert result.status == "unique"
        assert result.rate == pytest.approx(0.0, abs=1e-6)

    def test_rates_closer_than_the_tolerance_are_one_root(self):
        """Documented resolution: 0% and 0.00005% are not told apart at the default tolerance."""
        flows = [-1.0, 2.0000005, -1.0000005]
        assert internal_rate_of_return(flows).status == "unique"
        finer = internal_rate_of_return(flows, tolerance=1e-9)
        assert finer.status == "multiple"
        assert finer.roots == pytest.approx((0.0, 5e-7), abs=1e-9)

    def test_root_far_below_the_domain_does_not_crash(self):
        """-1 then 1e-300 four periods later: the only rate is far below -99%, so there is none."""
        assert internal_rate_of_return([-1.0, 0.0, 0.0, 0.0, 1e-300]).status == "none"

    def test_huge_magnitudes_are_scaled_before_solving(self):
        result = internal_rate_of_return([-1e300, 1e300, 1e-10])
        assert result.status == "unique"
        assert result.rate == pytest.approx(0.0, abs=1e-9)

    def test_root_exactly_at_the_lower_bound_is_admissible(self):
        result = internal_rate_of_return([-100.0, 1.0])
        assert result.status == "unique"
        assert result.rate == pytest.approx(-0.99, abs=1e-12)

    def test_scaling_the_flows_does_not_change_the_rate(self):
        flows = [-300.0, 50.0, 70.0, 95.0, 120.0, 150.0]
        base = internal_rate_of_return(flows).rate
        assert internal_rate_of_return([f * 1e9 for f in flows]).rate == pytest.approx(base, abs=1e-12)
        assert internal_rate_of_return([f * 1e-9 for f in flows]).rate == pytest.approx(base, abs=1e-12)

    def test_roots_just_inside_the_bounds_are_kept(self):
        low = internal_rate_of_return([-100.0, 1.0000005])
        assert low.status == "unique" and low.rate == pytest.approx(-0.989999995, abs=1e-10)
        high = internal_rate_of_return([-1.0, 10.9999995])
        assert high.status == "unique" and high.rate == pytest.approx(9.9999995, abs=1e-9)

    def test_tiny_late_flow_that_matters_near_minus_99_percent_is_kept(self):
        """A flow of 1e-201 in period 101 is discounted by up to 100^101: it is not negligible."""
        flows = [-1.0] + [0.0] * 100 + [1e-201]
        result = internal_rate_of_return(flows)
        assert result.status == "unique"
        assert result.rate == pytest.approx(-0.9897694027, abs=1e-9)
        assert net_present_value(result.rate, flows) == pytest.approx(0.0, abs=1e-9)

    def test_tiny_flow_in_a_long_sequence_does_not_overflow_the_cutoff(self):
        """A flow of 1e-250 in period 155: the cutoff is evaluated in logarithms."""
        flows = [-1.0] + [0.0] * 154 + [1e-250]
        result = internal_rate_of_return(flows)
        assert result.status == "unique"
        assert result.rate == pytest.approx(-0.975616459, abs=1e-8)

    def test_two_rates_a_tenth_of_a_point_apart_are_both_found(self):
        """Roots at 10.06% and 10.16% were inside one cell of a coarser scan."""
        a, b = 1 / 1.1006, 1 / 1.1016
        result = internal_rate_of_return([a * b, -(a + b), 1.0])
        assert result.status == "multiple"
        assert result.roots == pytest.approx((0.1006, 0.1016), abs=1e-9)
