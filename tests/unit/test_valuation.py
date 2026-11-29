"""Unit tests for the Monte Carlo DCF engine."""

from __future__ import annotations

import numpy as np
import pytest

from src.core.valuation import (
    MonteCarloConfig,
    dcf_valuation,
    internal_rate_of_return,
    run_monte_carlo,
    run_monte_carlo_enterprise_value,
)


class TestMonteCarloBasic:
    def test_returns_correct_n_samples(self):
        flujos = np.array([50.0, 70.0, 95.0, 120.0, 150.0])
        cfg = MonteCarloConfig(n_iterations=1000, horizon_years=5, seed=42)
        result = run_monte_carlo(flujos, cfg)
        assert result.vpn_samples.shape == (1000,)
        assert result.tir_proy_samples.shape == (1000,)

    def test_deterministic_with_same_seed(self):
        flujos = np.array([50.0, 70.0, 95.0, 120.0, 150.0])
        cfg1 = MonteCarloConfig(n_iterations=2000, horizon_years=5, seed=42)
        cfg2 = MonteCarloConfig(n_iterations=2000, horizon_years=5, seed=42)
        r1 = run_monte_carlo(flujos, cfg1)
        r2 = run_monte_carlo(flujos, cfg2)
        np.testing.assert_array_equal(r1.vpn_samples, r2.vpn_samples)

    def test_different_seeds_produce_different_results(self):
        flujos = np.array([50.0, 70.0, 95.0, 120.0, 150.0])
        r1 = run_monte_carlo(flujos, MonteCarloConfig(n_iterations=1000, seed=1))
        r2 = run_monte_carlo(flujos, MonteCarloConfig(n_iterations=1000, seed=2))
        assert not np.array_equal(r1.vpn_samples, r2.vpn_samples)


class TestMonteCarloBehavior:
    def test_high_investment_low_prob_success(self):
        """Massive investment relative to flujos should give low P(VPN>0)."""
        flujos = np.array([10.0, 10.0, 10.0, 10.0, 10.0])
        cfg = MonteCarloConfig(n_iterations=5000, wacc_pct=20.0, inversion_inicial=1000.0, seed=42)
        result = run_monte_carlo(flujos, cfg)
        assert result.prob_exito_vpn_positivo() < 0.05

    def test_low_investment_high_prob_success(self):
        """Tiny investment vs large flujos should give P(VPN>0) close to 1."""
        flujos = np.array([100.0, 200.0, 300.0, 400.0, 500.0])
        cfg = MonteCarloConfig(n_iterations=5000, wacc_pct=5.0, inversion_inicial=10.0, seed=42)
        result = run_monte_carlo(flujos, cfg)
        assert result.prob_exito_vpn_positivo() > 0.95

    def test_zero_inversion_is_pure_dcf(self):
        flujos = np.array([100.0, 100.0, 100.0, 100.0, 100.0])
        cfg_no_inv = MonteCarloConfig(n_iterations=2000, wacc_pct=10.0, inversion_inicial=0.0, seed=42)
        cfg_big_inv = MonteCarloConfig(n_iterations=2000, wacc_pct=10.0, inversion_inicial=500.0, seed=42)
        r_no = run_monte_carlo(flujos, cfg_no_inv)
        r_big = run_monte_carlo(flujos, cfg_big_inv)
        assert r_no.vpn_mean > r_big.vpn_mean
        assert r_no.vpn_mean - r_big.vpn_mean == pytest.approx(500.0, abs=0.01)


class TestMonteCarloPerformance:
    def test_10k_iterations_under_one_second(self):
        """Smoke test that vectorized impl is fast enough for an API."""
        import time
        flujos = np.array([50.0, 70.0, 95.0, 120.0, 150.0])
        cfg = MonteCarloConfig(n_iterations=10_000, seed=42)
        t0 = time.perf_counter()
        run_monte_carlo(flujos, cfg)
        elapsed = time.perf_counter() - t0
        assert elapsed < 1.0, f"Too slow: {elapsed*1000:.0f}ms"


class TestMonteCarloValidation:
    def test_rejects_mismatched_horizon(self):
        flujos = np.array([50.0, 70.0])  # only 2 elements
        cfg = MonteCarloConfig(n_iterations=100, horizon_years=5, seed=42)
        with pytest.raises(ValueError, match="horizon_years"):
            run_monte_carlo(flujos, cfg)


class TestSummary:
    def test_summary_has_expected_keys(self):
        flujos = np.array([50.0, 70.0, 95.0, 120.0, 150.0])
        cfg = MonteCarloConfig(n_iterations=5000, wacc_pct=15.0, inversion_inicial=300.0, seed=42)
        result = run_monte_carlo(flujos, cfg)
        s = result.summary(wacc_pct=15.0)
        assert "vpn" in s
        assert s["mode"] == "project_npv_without_terminal_value"
        assert "tir_proyecto" in s
        assert "tir_inversionista" not in s
        assert "prob_supera_wacc" in s["tir_proyecto"]
        assert s["tir_proyecto"]["n_unique"] == 5000


class TestMonteCarloInvariant:
    """REGRESSION: when growth = 0 for all years, the Monte Carlo VPN MUST
    equal the deterministic DCF textbook formula. Caught a bug where the
    cost-drag formula `(1 - cumulative_growth_cost * 0.1)` produced a 10%
    systemic bias even when no uncertainty was specified."""

    def test_zero_growth_matches_textbook(self):
        flujos = np.array([50.0, 70.0, 95.0, 120.0, 150.0])
        wacc = 0.15
        years = np.arange(1, 6)
        discount = 1.0 / (1.0 + wacc) ** years
        vpn_manual = float(np.sum(flujos * discount) - 300.0)

        cfg = MonteCarloConfig(
            n_iterations=2000, horizon_years=5, wacc_pct=15.0, inversion_inicial=300.0, seed=42,
            growth_revenue_pesimista=0.0, growth_revenue_probable=0.0, growth_revenue_optimista=0.0,
            growth_costs_pesimista=0.0, growth_costs_probable=0.0, growth_costs_optimista=0.0,
        )
        result = run_monte_carlo(flujos, cfg)
        np.testing.assert_allclose(result.vpn_mean, vpn_manual, atol=0.01)
        np.testing.assert_allclose(result.vpn_std, 0.0, atol=0.01)

    def test_annuity_zero_growth(self):
        flujos = np.array([100.0] * 5)
        vpn_manual = sum(100 / (1.1**y) for y in range(1, 6))

        cfg = MonteCarloConfig(
            n_iterations=2000, horizon_years=5, wacc_pct=10.0, inversion_inicial=0.0, seed=42,
            growth_revenue_pesimista=0.0, growth_revenue_probable=0.0, growth_revenue_optimista=0.0,
            growth_costs_pesimista=0.0, growth_costs_probable=0.0, growth_costs_optimista=0.0,
        )
        result = run_monte_carlo(flujos, cfg)
        np.testing.assert_allclose(result.vpn_mean, vpn_manual, atol=0.01)


DEGENERATE = dict(
    growth_revenue_pesimista=0.0, growth_revenue_probable=0.0, growth_revenue_optimista=0.0,
    growth_costs_pesimista=0.0, growth_costs_probable=0.0, growth_costs_optimista=0.0,
)
FLOWS = np.array([50.0, 70.0, 95.0, 120.0, 150.0])


class TestProjectModeInvariant:
    """Fixed seed and degenerate distributions: every sample is the deterministic project NPV."""

    def test_every_sample_equals_the_independent_discount_minus_the_investment(self):
        cfg = MonteCarloConfig(n_iterations=500, wacc_pct=15.0, inversion_inicial=300.0, seed=7, **DEGENERATE)
        result = run_monte_carlo(FLOWS, cfg)
        expected = 50 / 1.15 + 70 / 1.15**2 + 95 / 1.15**3 + 120 / 1.15**4 + 150 / 1.15**5 - 300.0
        np.testing.assert_allclose(result.vpn_samples, np.full(500, expected), rtol=1e-12)

    def test_no_terminal_value_is_added(self):
        """The project NPV is far below the enterprise value of the same flows."""
        cfg = MonteCarloConfig(n_iterations=10, wacc_pct=15.0, inversion_inicial=0.0, seed=7, **DEGENERATE)
        project = run_monte_carlo(FLOWS, cfg).vpn_samples[0]
        enterprise = run_monte_carlo_enterprise_value(FLOWS, cfg, terminal_growth_pct=2.0).ev_samples[0]
        assert enterprise - project == pytest.approx(150.0 * 1.02 / (0.15 - 0.02) / 1.15**5)

    def test_config_has_no_tax_or_turnover_inputs(self):
        """Release v0.2 accepted these fields and ignored them."""
        for name in ("tax_rate_pct", "rotacion_cxc_min_dias", "rotacion_cxp_max_dias"):
            with pytest.raises(TypeError, match="unexpected keyword"):
                MonteCarloConfig(**{name: 30})


class TestProjectModeIRR:
    def test_degenerate_sample_equals_the_solved_rate_of_the_full_sequence(self):
        cfg = MonteCarloConfig(n_iterations=50, wacc_pct=15.0, inversion_inicial=300.0, seed=7, **DEGENERATE)
        result = run_monte_carlo(FLOWS, cfg)
        exact = internal_rate_of_return([-300.0, *FLOWS]).rate
        np.testing.assert_allclose(result.tir_proy_samples, np.full(50, exact), atol=1e-9)
        assert (result.n_tir_unique, result.n_tir_none, result.n_tir_several_sign_changes) == (50, 0, 0)

    def test_rate_exceeds_the_discount_rate_exactly_when_the_npv_is_positive(self):
        """For flows with one sign change, TIR > WACC and VPN > 0 are the same event."""
        cfg = MonteCarloConfig(n_iterations=4000, wacc_pct=20.0, inversion_inicial=330.0, seed=3)
        result = run_monte_carlo(FLOWS, cfg)
        assert result.n_tir_unique == 4000
        assert 0.0 < result.prob_exito_vpn_positivo() < 1.0
        np.testing.assert_array_equal(result.tir_proy_samples > 0.20, result.vpn_samples > 0)

    def test_without_an_investment_there_is_no_rate(self):
        cfg = MonteCarloConfig(n_iterations=200, wacc_pct=15.0, inversion_inicial=0.0, seed=7)
        result = run_monte_carlo(FLOWS, cfg)
        assert np.isnan(result.tir_proy_samples).all()
        assert (result.n_tir_unique, result.n_tir_none) == (0, 200)
        assert result.share_without_unique_tir == 1.0
        assert result.prob_exito_tir_supera_wacc(15.0) == 0.0
        assert result.summary(15.0)["tir_proyecto"]["mean"] is None

    def test_several_sign_changes_are_counted_and_no_rate_is_chosen(self):
        flows = np.array([230.0, -132.0, 0.0, 0.0, 0.0])  # with -100 up front: roots at 10% and 20%
        cfg = MonteCarloConfig(n_iterations=20, wacc_pct=15.0, inversion_inicial=100.0, seed=7, **DEGENERATE)
        result = run_monte_carlo(flows, cfg)
        assert np.isnan(result.tir_proy_samples).all()
        assert result.n_tir_several_sign_changes == 20
        assert internal_rate_of_return([-100.0, 230.0, -132.0]).status == "multiple"


class TestEnterpriseValueMode:
    def test_degenerate_sample_equals_the_deterministic_dcf(self):
        cfg = MonteCarloConfig(n_iterations=100, wacc_pct=12.0, seed=7, **DEGENERATE)
        result = run_monte_carlo_enterprise_value(FLOWS, cfg, terminal_growth_pct=2.5)
        reference = dcf_valuation(
            fcf_explicit=list(FLOWS), wacc_pct=12.0, terminal_growth_pct=2.5, net_debt=0.0, method="gordon_growth"
        )
        np.testing.assert_allclose(result.ev_samples, np.full(100, reference.enterprise_value), rtol=1e-12)

    def test_terminal_value_is_a_gordon_perpetuity_on_the_last_flow(self):
        cfg = MonteCarloConfig(n_iterations=100, wacc_pct=12.0, seed=7, **DEGENERATE)
        result = run_monte_carlo_enterprise_value(FLOWS, cfg, terminal_growth_pct=2.5)
        expected = 150.0 * 1.025 / (0.12 - 0.025) / 1.12**5
        np.testing.assert_allclose(result.terminal_pv_samples, np.full(100, expected), rtol=1e-12)
        np.testing.assert_allclose(result.ev_samples, result.explicit_pv_samples + result.terminal_pv_samples)

    def test_terminal_value_of_each_random_sample_follows_its_own_last_flow(self):
        cfg = MonteCarloConfig(n_iterations=2000, wacc_pct=12.0, seed=11)
        result = run_monte_carlo_enterprise_value(FLOWS, cfg, terminal_growth_pct=2.5)
        project = run_monte_carlo(FLOWS, cfg, inversion_inicial=0.0)
        np.testing.assert_allclose(result.explicit_pv_samples, project.vpn_samples, rtol=1e-12)
        assert result.ev_std > 0
        assert 0.5 < result.terminal_share_mean < 0.95

    def test_initial_investment_is_not_subtracted(self):
        with_investment = MonteCarloConfig(n_iterations=10, wacc_pct=12.0, inversion_inicial=300.0, seed=7, **DEGENERATE)
        without = MonteCarloConfig(n_iterations=10, wacc_pct=12.0, inversion_inicial=0.0, seed=7, **DEGENERATE)
        a = run_monte_carlo_enterprise_value(FLOWS, with_investment, 2.5).ev_samples
        b = run_monte_carlo_enterprise_value(FLOWS, without, 2.5).ev_samples
        np.testing.assert_array_equal(a, b)

    def test_discount_rate_must_exceed_terminal_growth(self):
        cfg = MonteCarloConfig(n_iterations=10, wacc_pct=3.0, seed=7)
        with pytest.raises(ValueError, match="must exceed"):
            run_monte_carlo_enterprise_value(FLOWS, cfg, terminal_growth_pct=3.0)

    def test_negative_last_flow_is_counted(self):
        flows = np.array([50.0, 70.0, 95.0, 120.0, -10.0])
        cfg = MonteCarloConfig(n_iterations=30, wacc_pct=12.0, seed=7, **DEGENERATE)
        result = run_monte_carlo_enterprise_value(flows, cfg, terminal_growth_pct=2.5)
        assert result.n_negative_terminal_value == 30
        assert result.summary()["mode"] == "enterprise_value_with_terminal_value"


class TestReviewRegressions:
    def test_enterprise_summary_has_no_nan_when_every_value_is_negative(self):
        import json

        flows = np.array([-1.0])
        cfg = MonteCarloConfig(n_iterations=5, horizon_years=1, wacc_pct=10.0, seed=7, **DEGENERATE)
        result = run_monte_carlo_enterprise_value(flows, cfg, terminal_growth_pct=2.0)
        np.testing.assert_allclose(result.ev_samples, np.full(5, -1 / 1.1 - 1.02 / 0.08 / 1.1))
        assert result.terminal_share_mean is None
        json.dumps(result.summary(), allow_nan=False)

    def test_terminal_growth_must_be_above_minus_100_percent(self):
        cfg = MonteCarloConfig(n_iterations=5, wacc_pct=10.0, seed=7)
        with pytest.raises(ValueError, match="greater than -100%"):
            run_monte_carlo_enterprise_value(FLOWS, cfg, terminal_growth_pct=-100.0)

    def test_rate_at_the_lower_bound_is_reported_by_the_vectorised_solver(self):
        """-100 then +1 has a rate of exactly -99%, the lower bound of the domain."""
        flows = np.array([1.0])
        cfg = MonteCarloConfig(
            n_iterations=4, horizon_years=1, wacc_pct=10.0, inversion_inicial=100.0, seed=7, **DEGENERATE
        )
        result = run_monte_carlo(flows, cfg)
        np.testing.assert_allclose(result.tir_proy_samples, np.full(4, -0.99), atol=1e-12)
        assert internal_rate_of_return([-100.0, 1.0]).rate == pytest.approx(-0.99)

    def test_api_rejects_flows_whose_result_is_not_finite(self):
        from fastapi.testclient import TestClient

        from src.api.main import app

        response = TestClient(app).post(
            "/api/v1/valuation/dcf",
            json={
                "country": "CO", "flujos_base": [1e308] * 5, "inversion_inicial": 0, "n_iterations": 100,
                "growth_revenue_pesimista": 0, "growth_revenue_probable": 0, "growth_revenue_optimista": 0,
                "growth_costs_pesimista": 0, "growth_costs_probable": 0, "growth_costs_optimista": 0,
            },
        )
        assert response.status_code == 422
        assert "finite" in response.json()["detail"]

    def test_vectorised_solver_does_not_invent_a_rate_when_values_overflow(self):
        """-1e308 then +1e308 has a rate of exactly 0%, not the lower bound."""
        from src.core.valuation.monte_carlo import _vectorized_irr

        rates, n_unique, n_none, n_several = _vectorized_irr(np.array([[-1e308, 1e308], [-100.0, 110.0]]))
        np.testing.assert_allclose(rates, [0.0, 0.10], atol=1e-9)
        assert (n_unique, n_none, n_several) == (2, 0, 0)

    def test_vectorised_solver_brackets_a_root_even_when_one_end_overflows(self):
        """-1 today and +1 after 155 periods has a rate of 0%; the value at -99% overflows."""
        from src.core.valuation.monte_carlo import _vectorized_irr

        row = np.array([[-1.0] + [0.0] * 154 + [1.0]])
        with np.errstate(over="ignore", invalid="ignore"):
            rates, n_unique, n_none, n_several = _vectorized_irr(row)
        np.testing.assert_allclose(rates, [0.0], atol=1e-9)
        assert (n_unique, n_none, n_several) == (1, 0, 0)
