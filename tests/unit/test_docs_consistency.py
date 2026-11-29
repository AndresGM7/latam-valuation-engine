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


def _row(text: str, label: str) -> str:
    """The single Markdown table row whose first cell starts with `label`."""
    rows = [
        line for line in text.splitlines()
        if line.startswith("|") and line.lstrip("| *").startswith(label)
    ]
    exact = [line for line in rows if line.split("|")[1].strip(" *") == label]
    rows = exact or rows
    assert len(rows) == 1, (label, rows)
    return rows[0]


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

    COUNTRIES = [
        (Country.UNITED_STATES, "United States", "wacc-us"),
        (Country.COLOMBIA, "Colombia", "wacc-co"),
        (Country.ARGENTINA, "Argentina", "wacc-ar"),
    ]

    @pytest.mark.parametrize(("country", "name", "css"), COUNTRIES)
    def test_readme_row_quotes_engine_output(self, country, name, css):
        r = wacc_from_defaults(country, beta_unlevered=1.2, debt_to_total_capital_pct=30.0)
        row = _row(_read("README.md"), name)
        assert f"| {r.wacc_pct:.2f}%" in row
        assert f"| {r.cost_of_equity_pct:.2f}% |" in row
        if country is not Country.UNITED_STATES:
            us = wacc_from_defaults(Country.UNITED_STATES, 1.2, 30.0)
            assert f"(+{r.wacc_pct - us.wacc_pct:.2f} pp)" in row

    @pytest.mark.parametrize(("country", "name", "css"), COUNTRIES)
    def test_landing_cells_quote_engine_output(self, country, name, css):
        r = wacc_from_defaults(country, beta_unlevered=1.2, debt_to_total_capital_pct=30.0)
        cells = re.findall(rf'<td class="wacc-val {css}">([0-9.]+%)', _read("landing/index.html"))
        assert cells == [f"{r.cost_of_equity_pct:.2f}%", f"{r.wacc_pct:.2f}%"]

    @pytest.mark.parametrize(
        ("label", "attribute"),
        [
            ("total ERP", "equity_risk_premium_pct"),
            ("`CRP`", "country_risk_premium_pct"),
            ("default spread", "default_spread_pct"),
            ("`kd`", "cost_of_debt_pretax_pct"),
        ],
    )
    def test_methodology_rows_quote_the_defaults(self, label, attribute):
        row = _row(_read("docs/methodology.md"), label)
        cells = [c.strip() for c in row.strip("|").split("|")][-3:]
        expected = [
            f"{getattr(DEFAULTS_2026[c], attribute):.2f}%"
            for c in (Country.COLOMBIA, Country.ARGENTINA, Country.UNITED_STATES)
        ]
        assert cells == expected


class TestCaseDocuments:
    CASES = [
        ("ecopetrol_fy2023", "docs/cases/Ecopetrol_2024.md", "USD", 3, "Value per ordinary share", "Equity value before minorities"),
        ("ypf_fy2023", "docs/cases/YPF_2024.md", "USD", 2, "Value per share", "Equity value before minorities"),
        ("walmex_fy2023", "docs/cases/walmex_2024.md", "MXN", 2, "Value per share", "Equity value"),
    ]

    @pytest.mark.parametrize(("case_id", "document", "unit", "decimals", "value_label", "equity_label"), CASES)
    def test_output_rows_quote_engine_output(self, case_id, document, unit, decimals, value_label, equity_label):
        r = evaluate_case(load_case(case_id))
        text = _read(document)
        expected = {
            value_label: f"**{unit} {r.value_per_share:.{decimals}f}**",
            "Market capitalisation": f"{unit} {_money(r.market_cap)} M",
            "Debt / (debt + equity)": f"{r.debt_to_total_capital_pct:.1f}%",
            "Cost of equity": f"{r.wacc.cost_of_equity_pct:.2f}%",
            "WACC": f"{r.wacc.wacc_pct:.2f}%",
            "Free cash flow, years 1 to 5": "; ".join(_money(f) for f in r.fcf),
            "Present value of explicit cash flows": f"{unit} {_money(r.dcf.explicit_period_pv)} M",
            "Present value of terminal value": f"{unit} {_money(r.dcf.terminal_value_pv)} M",
            "Enterprise value": f"{unit} {_money(r.dcf.enterprise_value)} M",
            "Net debt": f"{unit} {_money(r.dcf.net_debt)} M",
            equity_label: f"{unit} {_money(r.dcf.equity_value)} M",
        }
        wrong = {label: _row(text, label) for label, value in expected.items() if value not in _row(text, label)}
        assert not wrong, wrong

    @pytest.mark.parametrize(
        ("case_id", "document"),
        [("ecopetrol_fy2023", "docs/cases/Ecopetrol_2024.md"), ("ypf_fy2023", "docs/cases/YPF_2024.md")],
    )
    def test_minority_rows(self, case_id, document):
        r = evaluate_case(load_case(case_id))
        text = _read(document)
        assert f"USD {_money(r.non_controlling_interests)} M" in _row(text, "Non-controlling interests (book value)")
        assert f"USD {_money(r.equity_value_to_shareholders)} M" in _row(text, "Equity value to shareholders")

    def test_walmex_peso_discount_rate_row(self):
        r = evaluate_case(load_case("walmex_fy2023"))
        assert f"{r.discount_rate_pct:.2f}%" in _row(_read("docs/cases/walmex_2024.md"), "Discount rate, pesos")

    def test_ypf_sensitivity_rows(self):
        case = load_case("ypf_fy2023")
        text = _read("docs/cases/YPF_2024.md")
        for capex, label in ((5_000, "5,000 (scenario)"), (4_000, "4,000"), (3_000, "3,000")):
            variant = case.model_copy(deep=True)
            variant.inputs["capex_annual"].value = capex
            assert f"USD {evaluate_case(variant).value_per_share:.2f} |" in _row(text, label)

    def test_case_documents_do_not_claim_validation(self):
        for document in ("Ecopetrol_2024.md", "YPF_2024.md", "walmex_2024.md"):
            text = _read(f"docs/cases/{document}")
            assert "not a validation against any" in text
            assert "retrospective" in text
            assert "correctly conservative" not in text
            assert "tight match" not in text


class TestRetiredStatements:
    RETIRED = [
        r"30\s?[-–]\s?60\s?%",
        r"10,000\s?[×x]",
        r"~\s?120\s?ms",
        r"only open-source toolkit",
        r"único toolkit",
        r"public domain",
        r"free (api )?tier",
        r"pip install latam-valuation-engine",
        r"docker pull",
        r"api\.latam-valuation\.app",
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
