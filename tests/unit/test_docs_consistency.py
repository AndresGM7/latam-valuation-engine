"""Checks that the documentation agrees with the code in this checkout.

Three kinds of check:
- relative links in Markdown files point to files that exist;
- figures quoted in the documents equal what the engine computes now;
- statements that were retired for lack of evidence have not come back.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from src.core.valuation import Country, wacc_from_defaults
from src.core.valuation.cases import evaluate_case, load_case
from src.core.valuation.wacc import DEFAULTS_2026

ROOT = Path(__file__).resolve().parents[2]
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def _tracked_markdown() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    return [ROOT / line for line in out.splitlines() if line and not line.startswith("frontend/node_modules")]


def _read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def _money(x: float) -> str:
    return f"{x:,.0f}"


class TestLinks:
    def test_relative_markdown_links_resolve(self):
        broken = []
        for doc in _tracked_markdown():
            for target in LINK.findall(doc.read_text(encoding="utf-8")):
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                path = (doc.parent / target.split("#")[0]).resolve()
                if not path.exists():
                    broken.append(f"{doc.relative_to(ROOT)} -> {target}")
        assert not broken, broken


class TestCountryTable:
    """README and landing quote the default WACC for beta 1.2 and 30% debt."""

    @pytest.mark.parametrize("country", [Country.UNITED_STATES, Country.COLOMBIA, Country.ARGENTINA])
    def test_readme_and_landing_quote_engine_output(self, country):
        r = wacc_from_defaults(country, beta_unlevered=1.2, debt_to_total_capital_pct=30.0)
        for document in ("README.md", "landing/index.html"):
            text = _read(document)
            assert f"{r.wacc_pct:.2f}%" in text, (document, country.value, "WACC")
            assert f"{r.cost_of_equity_pct:.2f}%" in text, (document, country.value, "cost of equity")

    def test_readme_deltas_against_the_united_states(self):
        us = wacc_from_defaults(Country.UNITED_STATES, 1.2, 30.0)
        text = _read("README.md")
        for country in (Country.COLOMBIA, Country.ARGENTINA):
            delta = wacc_from_defaults(country, 1.2, 30.0).wacc_pct - us.wacc_pct
            assert f"(+{delta:.2f} pp)" in text

    @pytest.mark.parametrize("country", [Country.COLOMBIA, Country.ARGENTINA, Country.UNITED_STATES])
    def test_methodology_table_quotes_the_defaults(self, country):
        d = DEFAULTS_2026[country]
        text = _read("docs/methodology.md")
        for value in (
            d.equity_risk_premium_pct, d.country_risk_premium_pct,
            d.default_spread_pct, d.cost_of_debt_pretax_pct,
        ):
            assert f"{value:.2f}%" in text, (country.value, value)


class TestCaseDocuments:
    @pytest.mark.parametrize(
        ("case_id", "document", "unit", "decimals"),
        [
            ("ecopetrol_fy2023", "docs/cases/Ecopetrol_2024.md", "USD", 3),
            ("ypf_fy2023", "docs/cases/YPF_2024.md", "USD", 2),
            ("walmex_fy2023", "docs/cases/walmex_2024.md", "MXN", 2),
        ],
    )
    def test_document_quotes_engine_output(self, case_id, document, unit, decimals):
        r = evaluate_case(load_case(case_id))
        text = _read(document)
        expected = [
            f"**{unit} {r.value_per_share:.{decimals}f}**",
            f"{r.wacc.wacc_pct:.2f}%",
            f"{r.wacc.cost_of_equity_pct:.2f}%",
            f"{r.debt_to_total_capital_pct:.1f}%",
            f"{unit} {_money(r.market_cap)} M",
            f"{unit} {_money(r.dcf.enterprise_value)} M",
            f"{unit} {_money(r.dcf.net_debt)} M",
            f"{unit} {_money(r.dcf.equity_value)} M",
            "; ".join(_money(f) for f in r.fcf),
        ]
        missing = [e for e in expected if e not in text]
        assert not missing, missing

    def test_case_documents_do_not_claim_validation(self):
        for document in ("Ecopetrol_2024.md", "YPF_2024.md", "walmex_2024.md"):
            text = _read(f"docs/cases/{document}")
            assert "not a validation against any" in text
            assert "correctly conservative" not in text
            assert "tight match" not in text


class TestRetiredStatements:
    RETIRED = [
        r"30\s?[-–]\s?60\s?%",
        r"10,000\s?[×x]",
        r"~\s?120\s?ms",
        r"only open-source toolkit",
        r"public domain",
    ]

    @pytest.mark.parametrize(
        "document",
        ["README.md", "landing/index.html", "docs/methodology.md", "docs/cases/walmex_2024.md",
         "data/macro/EMBI_LATAM_README.md", "src/core/valuation/wacc.py", "src/api/main.py"],
    )
    def test_retired_statements_are_absent(self, document):
        text = _read(document)
        found = [pattern for pattern in self.RETIRED if re.search(pattern, text, flags=re.I)]
        if document == "data/macro/EMBI_LATAM_README.md":
            # That file explains that the earlier "public domain" statement had no source.
            found = [p for p in found if p != r"public domain"]
        assert not found, (document, found)

    def test_errata_is_linked_from_the_readme(self):
        assert "docs/ERRATA.md" in _read("README.md")
        assert "THIRD_PARTY.md" in _read("README.md")
