"""Checks that the documentation agrees with the code in this checkout.

- every generated block equals what `scripts/generate_docs.py` produces now;
- a few figures are checked again here, independently of that script;
- relative links in Markdown files point to files that exist;
- statements that were retired for lack of evidence have not come back.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import tomllib
from pathlib import Path

import pytest

from src.core.settings import Settings
from src.core.valuation import Country, wacc_from_defaults
from src.core.valuation.cases import evaluate_case, load_case
from src.core.valuation.wacc import DEFAULTS_2026

ROOT = Path(__file__).resolve().parents[2]
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def _generator():
    spec = importlib.util.spec_from_file_location("generate_docs", ROOT / "scripts" / "generate_docs.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _tracked_markdown() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    return [ROOT / line for line in out.splitlines() if line and not line.startswith("frontend/node_modules")]


def _read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def _row(text: str, label: str) -> str:
    """The single Markdown table row whose first cell is `label` (or, failing that, starts with it)."""
    rows = [
        line for line in text.splitlines()
        if line.startswith("|") and line.lstrip("| *").startswith(label)
    ]
    exact = [line for line in rows if line.split("|")[1].strip(" *") == label]
    rows = exact or rows
    assert len(rows) == 1, (label, rows)
    return rows[0]


class TestGeneratedBlocks:
    def test_every_generated_file_is_up_to_date(self):
        """Fails when a document was edited by hand inside a block or the code changed without regenerating."""
        stale = [
            path for path, text in _generator().render().items()
            if not (ROOT / path).exists() or (ROOT / path).read_text(encoding="utf-8") != text
        ]
        assert not stale, f"run `python scripts/generate_docs.py`: {stale}"

    def test_a_block_edited_by_hand_is_detected(self, tmp_path, monkeypatch):
        generator = _generator()
        fake_root = tmp_path / "repo"
        for path in generator.render():
            target = fake_root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text((ROOT / path).read_text(encoding="utf-8"), encoding="utf-8")
        tampered = fake_root / "docs/cases/YPF_2024.md"
        text = tampered.read_text(encoding="utf-8")
        row = _row(text, "WACC, U.S. dollars")
        tampered.write_text(text.replace(row, "| WACC, U.S. dollars | 1.00% |"), encoding="utf-8")
        monkeypatch.setattr(generator, "ROOT", fake_root)
        assert generator.main(["--check"]) == 1


class TestBlockInventory:
    def test_a_block_the_generator_does_not_know_is_rejected(self, tmp_path, monkeypatch):
        """A hand-made block with a stale figure must not survive the check unnoticed."""
        generator = _generator()
        fake_root = tmp_path / "repo"
        for path in generator.render():
            target = fake_root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text((ROOT / path).read_text(encoding="utf-8"), encoding="utf-8")
        readme = fake_root / "README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8")
            + "\n<!-- BEGIN GENERATED: extra -->\nWACC 99%\n<!-- END GENERATED: extra -->\n",
            encoding="utf-8",
        )
        monkeypatch.setattr(generator, "ROOT", fake_root)
        with pytest.raises(SystemExit, match="differ from the registered ones"):
            generator.render()


class TestIndependentSpotChecks:
    """Recomputed here without the generator, so an error in the generator cannot certify itself."""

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

    @pytest.mark.parametrize(("country", "name", "css"), COUNTRIES)
    def test_landing_cells_quote_engine_output(self, country, name, css):
        r = wacc_from_defaults(country, beta_unlevered=1.2, debt_to_total_capital_pct=30.0)
        cells = re.findall(rf'<td class="wacc-val {css}">([0-9,]+ %)', _read("landing/index.html"))
        spanish = lambda v: f"{v:.2f}".replace(".", ",") + " %"  # noqa: E731
        assert cells == [spanish(r.cost_of_equity_pct), spanish(r.wacc_pct)]

    def test_methodology_row_quotes_the_default_premiums(self):
        cells = [c.strip() for c in _row(_read("docs/methodology.md"), "total ERP").strip("|").split("|")][-3:]
        expected = [
            f"{DEFAULTS_2026[c].equity_risk_premium_pct:.2f}%"
            for c in (Country.COLOMBIA, Country.ARGENTINA, Country.UNITED_STATES)
        ]
        assert cells == expected

    @pytest.mark.parametrize(
        ("case_id", "document", "unit", "decimals"),
        [
            ("ecopetrol_fy2023", "docs/cases/Ecopetrol_2024.md", "USD", 3),
            ("ypf_fy2023", "docs/cases/YPF_2024.md", "USD", 2),
            ("walmex_fy2023", "docs/cases/walmex_2024.md", "MXN", 2),
        ],
    )
    def test_case_document_headline_rows(self, case_id, document, unit, decimals):
        r = evaluate_case(load_case(case_id))
        text = _read(document)
        assert f"**{unit} {r.value_per_share:.{decimals}f}**" in _row(text, "Value per share (model output)")
        assert f"{r.wacc.wacc_pct:.2f}%" in _row(text, "WACC, U.S. dollars")
        assert f"{unit} {r.dcf.enterprise_value:,.0f} M" in _row(text, "Enterprise value")


class TestLandingCountryRows:
    """Recomputed from the raw YAML, not from the pack loader the generator uses."""

    NAMES = {"AR": "Argentina", "BR": "Brasil", "CL": "Chile", "CO": "Colombia", "MX": "México", "PE": "Perú"}

    @staticmethod
    def _kinds(node) -> list[str]:
        found = []
        if isinstance(node, dict):
            if "kind" in node:
                found.append(node["kind"])
            for value in node.values():
                found.extend(TestLandingCountryRows._kinds(value))
        elif isinstance(node, list):
            for value in node:
                found.extend(TestLandingCountryRows._kinds(value))
        return found

    @pytest.mark.parametrize("code", ["AR", "BR", "CL", "CO", "MX", "PE"])
    def test_row_quotes_the_country_file(self, code):
        import yaml

        raw = yaml.safe_load(_read(f"data/countries/{code.lower()}.yaml"))
        kinds = self._kinds(raw)
        first_year = raw["reviewed"].year + 1
        schedule = {y: d["value"] for y, d in (raw.get("corporate_tax_schedule") or {}).items() if y <= first_year}
        tax = schedule[max(schedule)] if schedule else raw["corporate_tax_rate"]["value"]
        rows = re.findall(r"<tr>(.*?)</tr>", _read("landing/index.html"), flags=re.S)
        cells = [
            [c.strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row)]
            for row in rows if f"<td>{self.NAMES[code]}</td>" in row
        ]
        assert len(cells) == 1
        cells = cells[0]
        assert cells[2] == f"{tax * 100:g} %".replace(".", ",")
        assert cells[4] == f"{kinds.count('fact')} / {kinds.count('assumption')}"
        wage = raw["minimum_wage_monthly"]["value"]
        assert re.sub(r"\D", "", cells[1].split()[-1].split(",")[0]) == str(int(wage))


class TestLandingCountryExplorer:
    """The explorer's JSON is checked against the raw YAML and the engine, not against the generator."""

    @staticmethod
    def _data() -> dict:
        import json

        match = re.search(r'<script type="application/json" id="country-data">(.*?)</script>', _read("landing/index.html"), flags=re.S)
        assert match
        return json.loads(match.group(1).replace("<\\/", "</"))

    def test_explorer_lists_the_six_countries(self):
        assert set(self._data()) == {"AR", "BR", "CL", "CO", "MX", "PE"}

    @pytest.mark.parametrize("code", ["AR", "BR", "CL", "CO", "MX", "PE"])
    def test_rows_quote_the_country_file_and_the_source_registry(self, code):
        import yaml

        raw = yaml.safe_load(_read(f"data/countries/{code.lower()}.yaml"))
        registry = yaml.safe_load(_read("data/sources/sources.yaml"))
        registry = registry.get("sources", registry)
        entry = self._data()[code]
        assert entry["reviewed"] == raw["reviewed"].isoformat()
        assert entry["rows"], "each country shows at least one parameter"
        by_label = {r["label"]: r for r in entry["rows"]}
        wage = by_label["Salario mínimo mensual"]
        assert re.sub(r"\D", "", wage["value"].split(",")[0]) == str(int(raw["minimum_wage_monthly"]["value"]))
        assert wage["as_of"] == raw["minimum_wage_monthly"]["as_of"].isoformat()
        for row in entry["rows"]:
            assert row["kind"] in {"hecho", "supuesto"}
            if row["kind"] == "hecho":
                assert row["url"] in {s["url"] for s in registry.values()}, row
            else:
                assert row["url"] is None or row["url"] in {s["url"] for s in registry.values()}

    @pytest.mark.parametrize("code", ["AR", "BR", "CL", "CO", "MX", "PE"])
    def test_wacc_strip_matches_the_engine(self, code):
        w = wacc_from_defaults(Country(code), beta_unlevered=1.2, debt_to_total_capital_pct=30.0)
        shown = self._data()[code]["wacc"]
        assert shown["wacc"] == pytest.approx(w.wacc_pct, abs=0.005)
        assert shown["cost_of_equity"] == pytest.approx(w.cost_of_equity_pct, abs=0.005)
        assert shown["crp"] == DEFAULTS_2026[Country(code)].country_risk_premium_pct
        assert shown["erp"] == DEFAULTS_2026[Country(code)].equity_risk_premium_pct


class TestCanvasAttribution:
    @pytest.mark.parametrize("path", ["landing/index.html", "frontend/src/App.tsx", "frontend/src/components/CanvasBoard.tsx"])
    def test_shown_canvas_credits_both_authors_and_the_licence(self, path):
        text = _read(path)
        assert "Osterwalder" in text and "Pigneur" in text
        assert "creativecommons.org/licenses/by-sa/3.0/" in text
        assert "strategyzer.com" in text

    def test_landing_and_readme_deny_endorsement(self):
        assert "no está afiliado, patrocinado ni respaldado" in _read("landing/index.html")
        assert "not affiliated with, sponsored by or endorsed by Strategyzer AG" in _read("README.md")


class TestCustomerStepWording:
    RETIRED = ("Value Proposition Canvas", "perfil del cliente", "mapa de valor", "trabajos, dolores y ganancias",
               "Lo que intenta lograr", "Lo que le molesta", "Lo que espera ganar", "pains addressed", "pain relievers")

    @pytest.mark.parametrize("path", [
        "frontend/src/components/steps/CustomerSegmentsStep.tsx",
        "frontend/src/components/steps/ValuePropositionStep.tsx",
        "frontend/src/components/steps/ReviewStep.tsx",
        "frontend/src/lib/wizardStore.tsx",
        "landing/index.html",
    ])
    def test_visible_text_avoids_the_strategyzer_value_proposition_wording(self, path):
        text = _read(path)
        for phrase in self.RETIRED:
            assert phrase.lower() not in text.lower(), (path, phrase)


class TestMoneyTwoDecimals:
    """Amounts keep one convention (period for thousands, comma for decimals) and show two decimals."""

    AMOUNT = re.compile(r"^[A-Z]{3} \d{1,3}(\.\d{3})*,\d{2}$")

    def test_landing_table_wages_show_two_decimals(self):
        rows = re.findall(r"<tr>(.*?)</tr>", _read("landing/index.html"), flags=re.S)
        wages = [
            re.findall(r"<td[^>]*>(.*?)</td>", row)[1].strip()
            for row in rows if re.search(r"<td>(Argentina|Brasil|Chile|Colombia|México|Perú)</td>", row)
        ]
        assert len(wages) == 6
        assert all(self.AMOUNT.match(w) for w in wages), wages

    def test_landing_explorer_wages_show_two_decimals(self):
        import json

        match = re.search(r'<script type="application/json" id="country-data">(.*?)</script>', _read("landing/index.html"), flags=re.S)
        assert match
        data = json.loads(match.group(1).replace("<\\/", "</"))
        wages = [r["value"] for c in data.values() for r in c["rows"] if r["label"] == "Salario mínimo mensual"]
        assert len(wages) == 6
        assert all(self.AMOUNT.match(w) for w in wages), wages

    def test_wizard_money_helper_shows_two_decimals_and_counts_none(self, tmp_path):
        import shutil

        node = shutil.which("node")
        typescript = ROOT / "frontend/node_modules/typescript/lib/typescript.js"
        if node is None or not typescript.exists():
            pytest.skip("node or the frontend dependencies are not installed")
        script = (
            "const ts=require(process.argv[1]);const fs=require('fs');"
            "const js=ts.transpileModule(fs.readFileSync(process.argv[2],'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText;"
            "const m={exports:{}};new Function('module','exports',js)(m,m.exports);const f=m.exports;"
            "console.log(JSON.stringify([f.money(1621),f.money(1750905),f.money(0.5),f.money(-0.001),f.money(1234567.891),f.count(1621.4),f.count(2000)]));"
        )
        out = subprocess.run(
            [node, "-e", script, str(typescript), str(ROOT / "frontend/src/lib/format.ts")],
            capture_output=True, text=True, check=True,
        ).stdout
        import json

        assert json.loads(out) == ["1.621,00", "1.750.905,00", "0,50", "0,00", "1.234.567,89", "1.621", "2.000"]

    def test_results_table_counts_units_as_whole_numbers_and_amounts_as_money(self):
        text = _read("frontend/src/components/steps/ResultsStep.tsx")
        assert '["Unidades vendidas", [null, ...plan.yearly.units], count]' in text
        assert '["Ingresos", [null, ...plan.yearly.revenue], money]' in text

    def test_ledger_monthly_amounts_use_the_money_helper_and_notes_are_spanish(self):
        text = _read("frontend/src/lib/ledger.ts")
        assert "`${money(value)} ${monthly[1]} al mes`" in text
        assert "Definido en el cuestionario" in text

    def test_review_step_does_not_use_the_locale_formatter(self):
        assert "toLocaleString" not in _read("frontend/src/components/steps/ReviewStep.tsx")


class TestWizardMotion:
    def test_wizard_motion_has_a_reduced_motion_and_a_print_exit(self):
        css = _read("frontend/src/index.css")
        reduced = css[css.index("@media (prefers-reduced-motion: reduce)"):]
        assert "body::after" in reduced and ".step-enter" in reduced and "animation: none" in reduced
        printed = css[css.index("@media print"):]
        assert "body::after" in printed

    def test_glass_is_screen_only_so_the_printed_board_stays_plain(self):
        css = _read("frontend/src/index.css")
        assert re.search(r"@media screen\s*\{\s*\.glass\s*\{", css)


class TestSeasonPresets:
    def test_every_wizard_preset_has_twelve_usable_weights_and_the_first_is_flat(self):
        text = _read("frontend/src/lib/seasonality.ts")
        weights = [
            [float(x) for x in row.split(",")]
            for row in re.findall(r"weights: \[([\d.,\s]+)\]", text)
        ]
        assert len(weights) == 4
        assert all(len(w) == 12 and min(w) >= 0 and sum(w) > 0 for w in weights)
        assert "label: \"Sin estacionalidad\"" in text and "weights: FLAT_SEASON" in text

    def test_the_presets_are_described_as_illustrative_not_measured(self):
        text = _read("frontend/src/lib/seasonality.ts")
        assert "not measurements" in text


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


class TestCaseDocumentWording:
    def test_case_documents_do_not_claim_validation(self):
        for document in ("Ecopetrol_2024.md", "YPF_2024.md", "walmex_2024.md"):
            text = _read(f"docs/cases/{document}")
            assert "not a validation against any" in text
            assert "retrospective" in text
            assert "correctly conservative" not in text
            assert "tight match" not in text

    def test_output_table_holds_outputs_only(self):
        """The market price is a fact: it is quoted in a note, never as a row of the output table."""
        for document in ("Ecopetrol_2024.md", "YPF_2024.md", "walmex_2024.md"):
            text = _read(f"docs/cases/{document}")
            begin, end = "<!-- BEGIN GENERATED: output -->", "<!-- END GENERATED: output -->"
            table = text[text.index(begin):text.index(end)]
            assert "Value per share (model output)" in table
            assert "Market price" not in table and "(fact)" not in table
            assert "not an output of the model" in text


class TestRetiredStatements:
    UNIQUENESS = [r"\bthe only\b", r"only open-source", r"\búnico\b"]
    RETIRED = [
        r"30\s?[-–]\s?60\s?%",
        r"10,000\s?[×x]",
        r"~\s?120\s?ms",
        r"public domain",
        r"free (api )?tier",
        r"pip install latam-valuation-engine",
        r"docker pull",
        r"api\.latam-valuation\.app",
        *UNIQUENESS,
    ]

    @pytest.mark.parametrize(
        "document",
        ["README.md", "landing/index.html", "docs/methodology.md", "THIRD_PARTY.md",
         "docs/cases/Ecopetrol_2024.md", "docs/cases/YPF_2024.md", "docs/cases/walmex_2024.md",
         "data/macro/EMBI_LATAM_README.md", "src/core/valuation/wacc.py", "src/api/main.py"],
    )
    def test_retired_statements_are_absent(self, document):
        text = _read(document)
        found = [pattern for pattern in self.RETIRED if re.search(pattern, text, flags=re.I)]
        if document == "data/macro/EMBI_LATAM_README.md":
            # That file explains that the earlier "public domain" statement had no source.
            found = [p for p in found if p != r"public domain"]
        assert not found, (document, found)

    @pytest.mark.parametrize("document", ["docs/ERRATA.md", "CHANGELOG.md"])
    def test_no_uniqueness_claim_survives_even_as_a_quotation(self, document):
        """The errata and the changelog quote other retired statements, but not this one."""
        text = _read(document)
        assert not [p for p in self.UNIQUENESS if re.search(p, text, flags=re.I)]

    def test_errata_is_linked_from_the_readme(self):
        assert "docs/ERRATA.md" in _read("README.md")
        assert "THIRD_PARTY.md" in _read("README.md")


class TestVersion:
    def test_package_settings_and_api_declare_the_same_version(self):
        from src.api.main import app

        declared = tomllib.loads(_read("pyproject.toml"))["project"]["version"]
        assert Settings().app_version == declared
        assert app.version == declared
