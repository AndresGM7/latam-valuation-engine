"""The result charts of the landing come from the engine's own output and say what they show."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import generate_docs as docs  # noqa: E402

LANDING = (ROOT / "landing" / "index.html").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def evaluation():
    return docs.questionnaire_example()[1]


class TestPlanCharts:
    def test_the_landing_carries_five_labelled_charts(self):
        block = LANDING.split("<!-- BEGIN GENERATED: plan-charts -->")[1].split("<!-- END GENERATED: plan-charts -->")[0]
        assert block.count("<svg") == 5
        labels = re.findall(r'role="img" aria-label="([^"]+)"', block)
        assert len(labels) == 5 and all(len(x) > 30 for x in labels)

    def test_the_loan_caption_states_the_engine_figures(self, evaluation):
        loan = evaluation.solidity["loan"]
        caption = docs.landing_plan_charts()
        assert docs.es_money(loan["disbursed"], evaluation.currency) in caption
        assert docs.es_money(loan["payment"][0], evaluation.currency) in caption

    def test_every_bar_chart_fits_inside_its_frame(self, evaluation):
        for svg in (docs.chart_amortization(evaluation), docs.chart_costs(evaluation)):
            for y, height in re.findall(r'<rect x="[\d.]+" y="(-?[\d.]+)" width="[\d.]+" height="(-?[\d.]+)"', svg):
                assert float(height) >= 0
                assert float(y) >= docs.CHART_TOP - 0.5

    def test_the_generated_block_matches_the_generator(self):
        assert docs.landing_plan_charts() in LANDING

    def test_compact_labels_use_the_spanish_decimal_comma(self):
        assert docs.es_compact(2_500_000) == "2,5 M"
        assert docs.es_compact(1_200_000_000) == "1,2 mil M"
        assert docs.es_compact(560_000) == "560 mil"
        assert docs.es_compact(-46_500_000) == "-46,5 M"
