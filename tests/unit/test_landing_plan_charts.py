"""The result view of the landing comes from the engine's own output, says what it shows and uses one accent."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import generate_docs as docs  # noqa: E402

LANDING = (ROOT / "landing" / "index.html").read_text(encoding="utf-8")
BLOCK = LANDING.split("<!-- BEGIN GENERATED: plan-charts -->")[1].split("<!-- END GENERATED: plan-charts -->")[0]
PANELS = ("mensual", "credito", "costos", "valor", "inflacion")


@pytest.fixture(scope="module")
def evaluation():
    return docs.questionnaire_example()[1]


class TestPlanView:
    def test_the_view_has_five_panels_and_a_tab_for_each(self):
        for key in PANELS:
            assert f'id="pp-{key}"' in BLOCK
            assert f'data-panel="{key}"' in BLOCK
        assert BLOCK.count('class="plan-panel') == 5

    def test_the_first_panel_is_the_one_open(self):
        assert 'class="plan-panel on" id="pp-mensual"' in BLOCK
        assert BLOCK.count("plan-panel on") == 1

    def test_every_chart_has_a_label_and_every_panel_a_table_of_its_data(self):
        for svg in re.findall(r'<svg [^>]*class="plan-chart"[^>]*>', BLOCK):
            assert 'role="img"' in svg and len(re.search(r'aria-label="([^"]+)"', svg).group(1)) > 30
        assert BLOCK.count('<details class="plan-data">') == 5

    def test_the_monthly_panel_offers_the_whole_horizon_and_each_year(self, evaluation):
        years = len(evaluation.monthly.revenue) // 12
        views = re.findall(r'data-view="([^"]+)"', BLOCK.split('id="pp-credito"')[0])
        assert views == ["todo", *[f"y{y}" for y in range(1, years + 1)]]
        assert BLOCK.split('id="pp-credito"')[0].count(" hidden") == years

    def test_the_hover_readouts_state_the_engine_figures(self, evaluation):
        loan = evaluation.solidity["loan"]
        assert docs.es_money(loan["disbursed"], evaluation.currency) in BLOCK
        assert docs.es_money(loan["payment"][0], evaluation.currency) in BLOCK
        net = evaluation.solidity["costs"]["net_income"][0]
        assert docs.es_money(net, evaluation.currency) in BLOCK

    def test_every_cost_line_can_be_highlighted_and_has_its_own_readout(self):
        for key, _, _ in docs.COST_LINES:
            assert f'data-v="{key}"' in BLOCK
            assert f'data-r-{key}="' in BLOCK

    def test_only_greys_and_the_one_accent_colour_the_data(self):
        colours = set(re.findall(r'(?:fill|stroke|background)[=:]"?(#[0-9a-fA-F]{6})', BLOCK))
        for colour in colours:
            r, g, b = (int(colour[i : i + 2], 16) for i in (1, 3, 5))
            grey = max(r, g, b) - min(r, g, b) <= 24
            assert grey or colour.lower() == docs.ACCENT

    def test_every_bar_fits_inside_its_frame(self, evaluation):
        for svg in re.findall(r"<svg .*?</svg>", BLOCK):
            svg = re.sub(r'<rect [^>]*class="band"/>', "", svg)
            for y, height in re.findall(r'<rect x="[\d.]+" y="(-?[\d.]+)" width="[\d.]+" height="(-?[\d.]+)"', svg):
                assert float(height) >= 0
                assert float(y) >= docs.CHART_TOP - 0.5

    def test_the_generated_block_matches_the_generator(self):
        assert docs.landing_plan_charts().strip() in BLOCK

    def test_compact_labels_use_the_spanish_decimal_comma(self):
        assert docs.es_compact(2_500_000) == "2,5 M"
        assert docs.es_compact(1_200_000_000) == "1,2 mil M"
        assert docs.es_compact(560_000) == "560 mil"
        assert docs.es_compact(-46_500_000) == "-46,5 M"


class TestEvenYears:
    def test_each_tab_carries_a_star(self):
        tabs = re.findall(r'<button data-panel="[a-z]+".*?</button>', BLOCK)
        assert len(tabs) == 5 and all('class="star"' in tab for tab in tabs)

    def test_even_years_sit_on_a_lighter_band_and_odd_years_do_not(self, evaluation):
        n = len(evaluation.inputs.revenue)
        costs = re.search(r'<div class="plan-panel" id="pp-costos".*?</svg>', BLOCK, re.S).group(0)
        bands = re.findall(r'<rect x="([\d.]+)" y="[\d.-]+" width="([\d.]+)" height="[\d.]+" fill="#ece6d8" fill-opacity=".06" class="band"/>', costs)
        assert len(bands) == n // 2
        slot = (docs.CHART_W - docs.CHART_LEFT - docs.CHART_RIGHT) / n
        for k, (x, _) in enumerate(bands):
            assert float(x) == pytest.approx(docs.CHART_LEFT + (2 * k + 1) * slot, abs=0.1)

    def test_the_monthly_bars_of_even_years_have_a_different_tone(self):
        monthly = BLOCK.split('id="pp-credito"')[0]
        assert 'fill="#6d6e62" class="bar"' in monthly and 'fill="#45463f" class="bar"' in monthly


class TestLandingScript:
    def test_filters_toggle_the_hidden_attribute_because_svg_has_no_hidden_property(self):
        assert "toggleAttribute('hidden'" in LANDING
        assert ".hidden =" not in LANDING.split("Resultado del plan")[1].split("IntersectionObserver")[0]
