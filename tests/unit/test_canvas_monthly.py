"""The monthly view: it spreads each year over its months and finds the month with the lowest cash."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.core.canvas.analysis import evaluate
from src.core.canvas.questionnaire import Market

from .canvas_fixtures import make_pack, make_questionnaire

ROOT = Path(__file__).resolve().parents[2]
PACK = make_pack()
DECEMBER_PEAK = [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 4]


def with_season(weights, start_month=1):
    base = make_questionnaire()
    market = Market(**{**base.market.model_dump(), "seasonality": weights})
    return make_questionnaire(market=market, start_month=start_month)


def run(q):
    return evaluate(q, PACK, iterations=200, seed=3)


class TestReconciliation:
    @pytest.mark.parametrize("weights", [None, DECEMBER_PEAK])
    def test_months_of_a_year_add_up_to_the_yearly_plan(self, weights):
        e = run(with_season(weights))
        m = e.monthly
        for t in range(4):
            months = slice(1 + t * 12, 1 + (t + 1) * 12)
            assert sum(m.revenue[months]) == pytest.approx(e.inputs.revenue[t])
            assert sum(m.free_cash_flow[months]) == pytest.approx(e.plan.cash_flow.free_cash_flow[t + 1])

    @pytest.mark.parametrize("weights", [None, DECEMBER_PEAK])
    def test_cumulative_cash_at_each_year_end_is_the_yearly_cumulative(self, weights):
        e = run(with_season(weights))
        yearly, running = e.plan.cash_flow.free_cash_flow, 0.0
        for t, flow in enumerate(yearly):
            running += flow
            assert e.monthly.cumulative_cash[t * 12] == pytest.approx(running)

    def test_seasonality_moves_cash_between_months_and_leaves_the_valuation_alone(self):
        flat, seasonal = run(with_season(None)), run(with_season(DECEMBER_PEAK))
        assert seasonal.metrics["net_present_value"] == flat.metrics["net_present_value"]
        assert seasonal.metrics["peak_funding_need"] == flat.metrics["peak_funding_need"]


class TestSeasonality:
    def test_sales_follow_the_weights_of_the_calendar_month(self):
        e = run(with_season(DECEMBER_PEAK))
        first_year = e.monthly.revenue[1:13]
        december = first_year[11]
        assert december == max(first_year)
        prices = (1.0 + e.assumptions.inflation_rates[0]) ** (11 / 12)
        assert december / first_year[0] == pytest.approx(4.0 * prices)

    def test_a_year_that_starts_in_july_puts_the_peak_in_its_sixth_month(self):
        e = run(with_season(DECEMBER_PEAK, start_month=7))
        first_year = e.monthly.revenue[1:13]
        assert e.monthly.calendar_month[:12][first_year.index(max(first_year))] == 12
        assert first_year.index(max(first_year)) == 5

    def test_flat_seasonality_with_prices_rising_gives_each_month_more_than_the_last(self):
        first_year = run(with_season(None)).monthly.revenue[1:13]
        assert all(b > a for a, b in zip(first_year, first_year[1:], strict=False))

    def test_a_peak_after_the_slow_months_deepens_the_lowest_cash_point(self):
        slow_start = [0.2] * 6 + [1.0] * 5 + [6.0]
        flat, seasonal = run(with_season(None)), run(with_season(slow_start))
        assert seasonal.monthly.peak_funding_need >= flat.monthly.peak_funding_need


class TestPeak:
    def test_the_monthly_low_is_never_above_the_yearly_low(self):
        for weights in (None, DECEMBER_PEAK, [6.0] + [0.5] * 11):
            e = run(with_season(weights))
            assert e.monthly.peak_funding_need >= e.metrics["peak_funding_need"] - 1e-6

    def test_the_simulation_reports_the_range_of_the_monthly_low(self):
        p = run(with_season(DECEMBER_PEAK)).simulation["peak_funding_monthly_percentiles"]
        assert p["p5"] <= p["p25"] <= p["p50"] <= p["p75"] <= p["p95"]

    def test_the_payload_carries_the_monthly_series(self):
        body = run(with_season(DECEMBER_PEAK)).to_dict()["monthly"]
        assert len(body["revenue"]) == 49 and len(body["cumulative_cash"]) == 49
        assert len(body["calendar_month"]) == 48


class TestValidation:
    @pytest.mark.parametrize(
        "weights",
        [[1.0] * 11, [1.0] * 13, [0.0] * 12, [-1.0] + [1.0] * 11, [float("nan")] + [1.0] * 11],
    )
    def test_unusable_weights_are_rejected(self, weights):
        base = make_questionnaire()
        with pytest.raises(ValueError):
            Market(**{**base.market.model_dump(), "seasonality": weights})

    def test_a_month_with_no_sales_is_allowed(self):
        e = run(with_season([0.0] + [1.0] * 11))
        assert e.monthly.revenue[1] == 0.0


class TestRobustness:
    def test_twelve_tiny_weights_give_finite_figures(self):
        e = run(with_season([1e-320] * 12))
        assert all(abs(v) < float("inf") and v == v for v in e.monthly.cumulative_cash)

    def test_direct_callers_without_inflation_get_a_flat_price_path(self):
        from dataclasses import replace

        from src.core.canvas.monthly import monthly_view

        e = run(with_season(None))
        month = monthly_view(replace(e.inputs, inflation=None), e.plan, None, 1)
        assert month.revenue[1:13] == pytest.approx([e.inputs.revenue[0] / 12] * 12)

    def test_inflation_of_minus_one_is_refused(self):
        from dataclasses import replace

        from src.core.canvas.monthly import monthly_view

        e = run(with_season(None))
        with pytest.raises(ValueError):
            monthly_view(replace(e.inputs, inflation=[-1.0] * 4), e.plan, None, 1)

    @pytest.mark.parametrize("bad", [{"start_month": True}, {"seasonality": [True] + [1.0] * 11}])
    def test_json_booleans_are_not_months_or_weights(self, bad):
        base = make_questionnaire()
        with pytest.raises(ValueError):
            if "seasonality" in bad:
                Market(**{**base.market.model_dump(), **bad})
            else:
                make_questionnaire(**bad)


class TestDraftRestore:
    def test_a_saved_season_survives_a_reload_and_a_broken_one_falls_back_to_flat(self):
        import json
        import shutil
        import subprocess

        node = shutil.which("node")
        typescript = ROOT / "frontend/node_modules/typescript/lib/typescript.js"
        if node is None or not typescript.exists():
            pytest.skip("node or the frontend dependencies are not installed")
        script = (
            "const ts=require(process.argv[1]);const fs=require('fs');"
            "const js=ts.transpileModule(fs.readFileSync(process.argv[2],'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText;"
            "const m={exports:{}};new Function('module','exports',js)(m,m.exports);const f=m.exports.usableSeason;"
            "console.log(JSON.stringify([f([1,1,1,1,1,1,1,1,1,1,2,4]),f([1,2]),f(Array(12).fill(0)),f(null),f([...Array(11).fill(1),NaN]),f([...Array(11).fill(1),-1]),f('x')]));"
        )
        out = subprocess.run(
            [node, "-e", script, str(typescript), str(ROOT / "frontend/src/lib/seasonality.ts")],
            capture_output=True, text=True, check=True,
        ).stdout
        assert json.loads(out) == [True, False, False, False, False, False, False]

    def test_the_draft_restore_uses_that_check_for_the_season(self):
        text = _read_wizard_store()
        assert 'name === "seasonality") return usableSeason(value) ? value : template' in text


def _read_wizard_store() -> str:
    return (ROOT / "frontend/src/lib/wizardStore.tsx").read_text(encoding="utf-8")
