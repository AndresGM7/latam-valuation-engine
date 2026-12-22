"""Regenerate every engine figure quoted in the documentation.

Run from the project root:
    python scripts/generate_docs.py           # rewrite the generated blocks
    python scripts/generate_docs.py --check   # exit 1 if any block is out of date

A generated block sits between two HTML comments:

    <!-- BEGIN GENERATED: name -->
    ...
    <!-- END GENERATED: name -->

Everything inside a block is produced here from the code and from
`data/cases/*.yaml`; do not edit it by hand. Three kinds of number appear and
are kept apart: facts (with their source and locator), assumptions (with the
author's note) and engine outputs. A fact or an assumption is never presented
as an output.

The script also writes `docs/generated/figures.json`, a machine-readable copy
of the same figures.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.core.canvas.analysis import Evaluation, evaluate  # noqa: E402
from src.core.canvas.country import ASSET_CLASSES, list_country_packs, load_country_pack  # noqa: E402
from src.core.canvas.questionnaire import Questionnaire  # noqa: E402
from src.core.valuation import (  # noqa: E402
    Country,
    MonteCarloConfig,
    run_monte_carlo,
    wacc_from_defaults,
)
from src.core.valuation.cases import (  # noqa: E402
    Case,
    CaseResult,
    Datum,
    evaluate_case,
    load_case,
    load_sources,
)
from src.core.valuation.wacc import DEFAULTS_2026, MATURE_MARKET_ERP_PCT  # noqa: E402

BEGIN = "<!-- BEGIN GENERATED: {name} -->"
END = "<!-- END GENERATED: {name} -->"

SAMPLE_BETA = 1.2
SAMPLE_DEBT_PCT = 30.0
SAMPLE_FLOWS = [50.0, 70.0, 95.0, 120.0, 150.0]
SAMPLE_INVESTMENT = 300.0
SAMPLE_ITERATIONS = 10_000
TABLE_COUNTRIES = [
    (Country.UNITED_STATES, "United States", "wacc-us", "🇺🇸"),
    (Country.COLOMBIA, "Colombia", "wacc-co", "🇨🇴"),
    (Country.ARGENTINA, "Argentina", "wacc-ar", "🇦🇷"),
]

SPANISH_NAMES = {"United States": "Estados Unidos"}
SPANISH_COUNTRIES = {
    "ar": "Argentina", "br": "Brasil", "cl": "Chile", "co": "Colombia", "mx": "México", "pe": "Perú",
}
SPANISH_MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

LABELS = {
    "revenue_base": "Revenue, base year",
    "total_debt": "Debt",
    "cash": "Cash and equivalents",
    "shares_outstanding_m": "Shares outstanding",
    "price_per_share": "Share price",
    "non_controlling_interests": "Non-controlling interests (book value)",
    "risk_free_rate_pct": "Risk-free rate",
    "beta_unlevered": "Unlevered beta",
    "equity_risk_premium_pct": "Total equity risk premium",
    "mature_erp_pct": "Mature market equity risk premium",
    "country_risk_premium_pct": "Country risk premium",
    "sovereign_default_spread_pct": "Sovereign default spread",
    "fx_cop_per_usd_avg_2023": "Exchange rate, 2023 average",
    "fx_cop_per_usd_2023_12_29": "Exchange rate, 2023-12-29",
    "revenue_growth_pct": "Revenue growth",
    "ebitda_margin_pct": "EBITDA margin",
    "da_pct_of_revenue": "Depreciation and amortisation",
    "capex_annual": "Capital expenditure",
    "wc_pct_of_revenue_change": "Working capital",
    "tax_rate_pct": "Tax rate",
    "terminal_growth_pct": "Terminal growth",
    "inflation_rate_currency_pct": "Expected inflation, currency of the rate",
    "inflation_case_currency_pct": "Expected inflation, currency of the cash flows",
    # context figures
    "operating_profit_fy2023": "Operating profit, FY2023",
    "operating_result_fy2023": "Operating result, FY2023",
    "depreciation_amortisation_fy2023": "Depreciation and amortisation, FY2023",
    "depreciation_ppe_fy2023": "Depreciation of property, plant and equipment, FY2023",
    "depreciation_right_of_use_fy2023": "Depreciation of right-of-use assets, FY2023",
    "impairment_fy2023": "Impairment, FY2023",
    "purchase_of_ppe_fy2023": "Purchases of property, plant and equipment, FY2023",
    "purchase_of_exploration_assets_fy2023": "Purchases of exploration and evaluation assets, FY2023",
    "purchases_of_ppe_and_intangibles_fy2023": "Purchases of fixed and intangible assets, FY2023",
    "ads_price_usd": "ADS price",
    "shares_per_ads": "Shares per ADS",
    "broker_target_ubs": "UBS price target in force on the price date",
    "borrowings": "Loans",
    "lease_liabilities": "Lease liabilities",
    "ebitda_fy2023": "EBITDA, FY2023",
    "net_income_fy2023": "Net income, FY2023",
    # unverified references
    "sellside_target_price": "Sell-side target price",
    "sellside_target_price_average": "Sell-side target price, average",
    "sellside_wacc_pct": "Sell-side WACC",
    "v02_embi_spread_pct": "EMBI spread used as country risk premium",
    "v02_fx_risk_premium_pct": "FX risk premium",
}
CASE_DOCUMENTS = {
    "ecopetrol_fy2023": "docs/cases/Ecopetrol_2024.md",
    "ypf_fy2023": "docs/cases/YPF_2024.md",
    "walmex_fy2023": "docs/cases/walmex_2024.md",
}


# --------------------------------------------------------------------------- helpers


def money(x: float) -> str:
    return f"{x:,.0f}"


def number(value: float) -> str:
    if float(value).is_integer():
        return f"{value:,.0f}"
    return f"{value:,.2f}"


def quantity(value: float, unit: str) -> str:
    """A value with its unit, as stored in the case file."""
    if unit.startswith("%"):
        rest = unit[1:].lstrip(" ,")
        return f"{value:g}%" + (f" ({rest})" if rest else "")
    if "beta" in unit:
        return f"{value:.3f}"
    return f"{number(value)} {unit}"


def label(name: str) -> str:
    return LABELS.get(name, name.replace("_", " ").capitalize())


def replace_block(text: str, name: str, body: str, path: str) -> str:
    begin, end = BEGIN.format(name=name), END.format(name=name)
    if text.count(begin) != 1 or text.count(end) != 1:
        raise SystemExit(f"{path}: expected exactly one generated block named {name!r}")
    head, rest = text.split(begin)
    _, tail = rest.split(end)
    return f"{head}{begin}\n{body.rstrip()}\n{end}{tail}"


# ------------------------------------------------------------------ sample figures


def sample_wacc() -> dict[Country, object]:
    return {
        country: wacc_from_defaults(country, beta_unlevered=SAMPLE_BETA, debt_to_total_capital_pct=SAMPLE_DEBT_PCT)
        for country, *_ in TABLE_COUNTRIES
    }


def sample_monte_carlo():
    wacc = sample_wacc()[Country.COLOMBIA]
    config = MonteCarloConfig(
        n_iterations=SAMPLE_ITERATIONS, wacc_pct=wacc.wacc_pct, inversion_inicial=SAMPLE_INVESTMENT
    )
    return wacc, run_monte_carlo(np.array(SAMPLE_FLOWS), config)


def api_sample_response() -> dict:
    """The JSON the local API returns for the sample request."""
    from fastapi.testclient import TestClient

    from src.api.main import app

    response = TestClient(app).post(
        "/api/v1/valuation/dcf",
        json={
            "country": "CO",
            "flujos_base": SAMPLE_FLOWS,
            "inversion_inicial": SAMPLE_INVESTMENT,
            "beta_unlevered": SAMPLE_BETA,
            "debt_to_total_capital_pct": SAMPLE_DEBT_PCT,
        },
    )
    response.raise_for_status()
    return {key: (round(value, 4) if isinstance(value, float) else value) for key, value in response.json().items()}


# ------------------------------------------------------------------------- README


def readme_wacc_table() -> str:
    waccs = sample_wacc()
    us = waccs[Country.UNITED_STATES]
    lines = ["| Country | WACC | Cost of equity |", "|---------|-----:|---------------:|"]
    for country, name, *_ in TABLE_COUNTRIES:
        r = waccs[country]
        delta = "" if country is Country.UNITED_STATES else f" (+{r.wacc_pct - us.wacc_pct:.2f} pp)"
        lines.append(f"| {name} | {r.wacc_pct:.2f}%{delta} | {r.cost_of_equity_pct:.2f}% |")
    return "\n".join(lines)


def readme_quickstart() -> str:
    wacc, mc = sample_monte_carlo()
    flows = ", ".join(f"{f:.1f}" for f in SAMPLE_FLOWS)
    return f"""```bash
git clone https://github.com/AndresGM7/latam-valuation-engine.git
cd latam-valuation-engine
pip install -e .

# WACC for a Colombian business (unlevered beta {SAMPLE_BETA}, {SAMPLE_DEBT_PCT:.0f}% debt)
python -c "
from src.core.valuation import wacc_from_defaults, Country
r = wacc_from_defaults(Country.COLOMBIA, beta_unlevered={SAMPLE_BETA}, debt_to_total_capital_pct={SAMPLE_DEBT_PCT})
print(f'CO WACC: {{r.wacc_pct:.2f}}%  Ke: {{r.cost_of_equity_pct:.2f}}%')
"
# CO WACC: {wacc.wacc_pct:.2f}%  Ke: {wacc.cost_of_equity_pct:.2f}%

# {SAMPLE_ITERATIONS:,}-iteration Monte Carlo of a project NPV (five years, no terminal value)
python -c "
import numpy as np
from src.core.valuation import MonteCarloConfig, run_monte_carlo
flujos = np.array([{flows}])
cfg = MonteCarloConfig(n_iterations={SAMPLE_ITERATIONS:_}, wacc_pct={wacc.wacc_pct:.2f}, inversion_inicial={SAMPLE_INVESTMENT})
res = run_monte_carlo(flujos, cfg)
print(f'VPN mean: {{res.vpn_mean:.1f}}M  P(VPN>0): {{res.prob_exito_vpn_positivo():.1%}}')
"
# VPN mean: {mc.vpn_mean:.1f}M  P(VPN>0): {mc.prob_exito_vpn_positivo():.1%}
```"""


# -------------------------------------------------------------------- methodology


def methodology_defaults_table() -> str:
    countries = [Country.COLOMBIA, Country.ARGENTINA, Country.UNITED_STATES]
    d = [DEFAULTS_2026[c] for c in countries]
    rows = [
        ("`rf`", "Risk-free rate", [x.risk_free_rate_pct for x in d]),
        ("total ERP", "Mature premium + CRP (column E)", [x.equity_risk_premium_pct for x in d]),
        ("`CRP`", "Country risk premium (column F)", [x.country_risk_premium_pct for x in d]),
        ("default spread", "Rating-based (column D)", [x.default_spread_pct for x in d]),
        ("`kd`", "`rf` + default spread", [x.cost_of_debt_pretax_pct for x in d]),
    ]
    lines = [
        "| Variable | Meaning | Colombia | Argentina | United States |",
        "|----------|---------|---------:|----------:|--------------:|",
    ]
    lines += [f"| {name} | {meaning} | " + " | ".join(f"{v:.2f}%" for v in values) + " |" for name, meaning, values in rows]
    lines += [
        "",
        f"In that edition the mature market premium is {MATURE_MARKET_ERP_PCT:.2f}%, and total ERP minus CRP",
        "equals it for every country; a unit test enforces this.",
    ]
    return "\n".join(lines)


# ------------------------------------------------------------------------ landing


def es_decimal(value: float) -> str:
    """Two decimals with the Spanish decimal comma."""
    return f"{value:.2f}".replace(".", ",")


def es_money(value: float, currency: str) -> str:
    """An amount with two decimals, period for thousands and comma for decimals."""
    return f"{currency} {value:,.2f}".replace(",", "\u00a0").replace(".", ",").replace("\u00a0", ".")


def landing_wacc_rows() -> str:
    waccs = sample_wacc()
    us = waccs[Country.UNITED_STATES]
    rows = []
    for country, name, css, flag in TABLE_COUNTRIES:
        r = waccs[country]
        ke_delta = wacc_delta = ""
        if country is not Country.UNITED_STATES:
            ke_delta = f'<span class="delta">+{es_decimal(r.cost_of_equity_pct - us.cost_of_equity_pct)} p. p.</span>'
            wacc_delta = f'<span class="delta">+{es_decimal(r.wacc_pct - us.wacc_pct)} p. p.</span>'
        rows.append(
            "          <tr>\n"
            f'            <td><span class="flag">{flag}</span><span class="country-name">{SPANISH_NAMES.get(name, name)}</span></td>\n'
            f'            <td class="wacc-val {css}">{es_decimal(r.cost_of_equity_pct)} %{ke_delta}</td>\n'
            f'            <td class="wacc-val {css}">{es_decimal(r.wacc_pct)} %{wacc_delta}</td>\n'
            "          </tr>"
        )
    return "\n".join(rows)


def landing_country_rows() -> str:
    rows = []
    for code in list_country_packs():
        p = load_country_pack(code)
        kinds = [d.kind for d in p.data().values()]
        if p.tax_loss_carryforward is not None:
            kinds.append(p.tax_loss_carryforward.kind)
        facts = kinds.count("fact")
        assumptions = kinds.count("assumption")
        latest = p.latest_inflation
        inflation = "n/d"
        if latest is not None:
            inflation = f"{latest.value * 100:.1f} % ({SPANISH_MONTHS[latest.as_of.month - 1]} {latest.as_of.year})".replace(".", ",")
        wage = es_money(p.minimum_wage_monthly.value, p.currency)
        tax = f"{p.tax_rate_datum(p.default_first_year)[1].value * 100:g} %".replace(".", ",")
        rows.append(
            "          <tr>\n"
            f"            <td>{SPANISH_COUNTRIES.get(code.lower(), p.name)}</td>\n"
            f'            <td class="num">{wage}</td>\n'
            f'            <td class="num">{tax}</td>\n'
            f'            <td class="num">{inflation}</td>\n'
            f'            <td class="num">{facts} / {assumptions}</td>\n'
            "          </tr>"
        )
    return "\n".join(rows)


def landing_country_data() -> str:
    """Headline parameters and default WACC of each country as JSON for the landing page explorer."""
    sources = load_sources()
    labels = {
        "minimum_wage_monthly": "Salario mínimo mensual",
        "corporate_tax_rate": "Impuesto de renta a empresas, año 1",
        "latest_inflation": "Última inflación anual",
        "expected_inflation": "Inflación esperada de largo plazo",
        "employer_cost_factor": "Costo total del empleador sobre el salario",
        "small_business_lending_rate": "Tasa de crédito a pequeñas empresas",
        "survival.5": "Negocios nuevos que siguen vivos a los 5 años",
    }
    countries = {}
    for code in list_country_packs():
        p = load_country_pack(code)
        data = p.data()
        tax_name, tax = p.tax_rate_datum(p.default_first_year)
        picked = {**data, "corporate_tax_rate": tax}
        rows = []
        for key, label in labels.items():
            d = picked.get(key)
            if d is None:
                continue
            if key == "employer_cost_factor":
                shown = f"{d.value:.2f}".replace(".", ",") + " ×"
            elif key == "minimum_wage_monthly":
                shown = es_money(d.value, p.currency)
            else:
                shown = f"{d.value * 100:.1f} %".replace(".", ",")
            src = sources.get(d.source) if d.source else None
            rows.append({
                "label": label,
                "value": shown,
                "kind": "supuesto" if d.kind == "assumption" else "hecho",
                "as_of": d.as_of.isoformat() if d.as_of else None,
                "source": src.title if src else None,
                "publisher": src.publisher if src else None,
                "url": src.url if src else None,
            })
        w = wacc_from_defaults(Country(code.upper()), beta_unlevered=SAMPLE_BETA, debt_to_total_capital_pct=SAMPLE_DEBT_PCT)
        countries[code.upper()] = {
            "name": SPANISH_COUNTRIES.get(code.lower(), p.name),
            "currency": p.currency,
            "reviewed": p.reviewed.isoformat(),
            "file": f"https://github.com/AndresGM7/latam-valuation-engine/blob/main/data/countries/{code.lower()}.yaml",
            "rows": rows,
            "wacc": {
                "cost_of_equity": round(w.cost_of_equity_pct, 2),
                "wacc": round(w.wacc_pct, 2),
                "erp": DEFAULTS_2026[Country(code.upper())].equity_risk_premium_pct,
                "crp": DEFAULTS_2026[Country(code.upper())].country_risk_premium_pct,
            },
        }
    body = json.dumps(countries, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return '        <script type="application/json" id="country-data">\n' + body + "\n        </script>"


def landing_python_sample() -> str:
    wacc, _ = sample_monte_carlo()
    flows = ", ".join(f"{f:.0f}" for f in SAMPLE_FLOWS)
    return f"""          <pre><code>from src.core.valuation import (
    wacc_from_defaults, Country
)
from src.core.valuation import (
    MonteCarloConfig, run_monte_carlo
)
import numpy as np

# WACC for a Colombian business
wacc = wacc_from_defaults(
    Country.COLOMBIA,
    beta_unlevered={SAMPLE_BETA},
    debt_to_total_capital_pct={SAMPLE_DEBT_PCT}
)
# → WACC: {wacc.wacc_pct:.2f}%   Ke: {wacc.cost_of_equity_pct:.2f}%

# {SAMPLE_ITERATIONS:,}-iteration project NPV
flujos = np.array([{flows}])  # USD millions
cfg = MonteCarloConfig(
    n_iterations={SAMPLE_ITERATIONS:_},
    wacc_pct=wacc.wacc_pct,
    inversion_inicial={SAMPLE_INVESTMENT}
)
result = run_monte_carlo(flujos, cfg)
print(f"VPN: {{result.vpn_mean:.1f}}M USD")
print(f"P(VPN>0): {{result.prob_exito_vpn_positivo():.0%}}")</code></pre>"""


def landing_sample_output() -> str:
    wacc, mc = sample_monte_carlo()
    return f"""          <pre><code>WACC: {wacc.wacc_pct:.2f}%   Ke: {wacc.cost_of_equity_pct:.2f}%
VPN: {mc.vpn_mean:.1f}M USD
P(VPN>0): {mc.prob_exito_vpn_positivo():.0%}
p05: {mc.vpn_p05:.1f}M  p50: {mc.vpn_p50:.1f}M  p95: {mc.vpn_p95:.1f}M
</code></pre>"""


def landing_country_loop() -> str:
    waccs = sample_wacc()
    lines = [
        f"# {country.value:5s}  Ke={waccs[country].cost_of_equity_pct:5.2f}%  WACC={waccs[country].wacc_pct:5.2f}%"
        for country, *_ in TABLE_COUNTRIES
    ]
    return f"""        <pre><code># Compute WACC for the three countries and compare
for c in [Country.UNITED_STATES, Country.COLOMBIA, Country.ARGENTINA]:
    r = wacc_from_defaults(c, beta_unlevered={SAMPLE_BETA}, debt_to_total_capital_pct={SAMPLE_DEBT_PCT})
    print(f"{{c.value:5s}}  Ke={{r.cost_of_equity_pct:5.2f}}%  WACC={{r.wacc_pct:5.2f}}%")

{chr(10).join(lines)}</code></pre>"""


def landing_api_response() -> str:
    return "        <pre><code>" + json.dumps(api_sample_response(), indent=2) + "</code></pre>"


# ----------------------------------------------------------------- landing: plan charts

CHART_W, CHART_LEFT, CHART_RIGHT, CHART_TOP = 640, 74, 12, 12
CHART_COLORS = {
    "capital": "#cfc8b9", "interest": "#ff7b5c", "cogs": "#6096ff", "payroll": "#aa78ff", "other": "#8a8474",
    "distribution": "#4fb3a2", "depreciation": "#62605a", "taxes": "#ec6060", "line": "#ece6d8", "real": "#ff7b5c",
    "bar": "#45463f",
}
COST_LINES = (
    ("cost_of_goods_sold", "costo variable de lo vendido", "cogs"),
    ("payroll", "salarios y cargas", "payroll"),
    ("other_operating", "otros gastos y publicidad", "other"),
    ("distribution", "distribución y comisiones", "distribution"),
    ("depreciation", "depreciación", "depreciation"),
    ("interest", "intereses", "interest"),
    ("taxes", "impuestos", "taxes"),
)


def es_compact(value: float) -> str:
    """A short axis label: 1,2 mil M, 3,4 M, 560 mil."""
    a = abs(value)
    for size, suffix, digits in ((1e9, " mil M", 1), (1e6, " M", 1), (1e3, " mil", 0)):
        if a >= size:
            return f"{value / size:.{digits}f}".replace(".", ",") + suffix
    return f"{value:.0f}"


def _svg(height: int, label: str, inner: str) -> str:
    return (
        f'<svg viewBox="0 0 {CHART_W} {height}" class="plan-chart" role="img" aria-label="{label}">{inner}</svg>'
    )


def _axis_text(x: float, y: float, text: str, anchor: str = "end") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" class="ax">{text}</text>'


def _legend(items: list[tuple[str, str]]) -> str:
    chips = "".join(
        f'<li><i style="background:{CHART_COLORS[color]}"></i>{name}</li>' for name, color in items
    )
    return f'<ul class="plan-legend">{chips}</ul>'


def chart_monthly(e: Evaluation) -> str:
    m = e.monthly
    months = len(m.revenue) - 1
    h_bars, h_line, gap = 90, 80, 30
    top2 = CHART_TOP + h_bars + gap
    height = top2 + h_line + 22
    plot_w = CHART_W - CHART_LEFT - CHART_RIGHT
    x = lambda i: CHART_LEFT + (i - 0.5) * plot_w / months  # noqa: E731
    top_rev = max(m.revenue[1:]) or 1.0
    bw = max(1.0, plot_w / months * 0.7)
    bars = "".join(
        f'<rect x="{x(i) - bw / 2:.1f}" y="{CHART_TOP + h_bars - v / top_rev * h_bars:.1f}" width="{bw:.1f}" '
        f'height="{v / top_rev * h_bars:.1f}" fill="{CHART_COLORS["bar"]}"/>'
        for i, v in enumerate(m.revenue) if i > 0
    )
    cash = m.cumulative_cash
    lo, hi = min(cash), max(cash)
    span = (hi - lo) or 1.0
    y2 = lambda v: top2 + h_line - (v - lo) / span * h_line  # noqa: E731
    xs = lambda i: CHART_LEFT + i * plot_w / months  # noqa: E731
    path = " ".join(f"{'M' if i == 0 else 'L'}{xs(i):.1f},{y2(v):.1f}" for i, v in enumerate(cash))
    zero = f'<line x1="{CHART_LEFT}" x2="{CHART_W - CHART_RIGHT}" y1="{y2(0):.1f}" y2="{y2(0):.1f}" class="zero"/>' if lo < 0 < hi else ""
    low = cash.index(lo)
    inner = (
        _axis_text(CHART_LEFT - 8, CHART_TOP + 9, es_compact(top_rev))
        + _axis_text(CHART_LEFT - 8, CHART_TOP + h_bars, "0")
        + bars
        + _axis_text(CHART_LEFT, top2 - 8, "caja acumulada (después de impuestos e inversión)", "start")
        + _axis_text(CHART_LEFT - 8, y2(hi) + 4, es_compact(hi))
        + (_axis_text(CHART_LEFT - 8, y2(lo) + 4, es_compact(lo)) if hi != lo else "")
        + zero
        + f'<path d="{path}" fill="none" stroke="{CHART_COLORS["line"]}" stroke-width="1.6"/>'
        + f'<circle cx="{xs(low):.1f}" cy="{y2(lo):.1f}" r="3.5" fill="{CHART_COLORS["interest"]}"/>'
        + _axis_text(CHART_LEFT, height - 4, "mes 1", "start")
        + _axis_text(CHART_W - CHART_RIGHT, height - 4, f"mes {months}")
    )
    return _svg(height, f"Ventas y caja mes a mes durante {months // 12} años; el punto más bajo de la caja es el mes {low}.", inner)


def chart_amortization(e: Evaluation) -> str:
    loan = e.solidity["loan"]
    n = len(loan["payment"])
    h = 130
    height = CHART_TOP + h + 24
    plot_w = CHART_W - CHART_LEFT - CHART_RIGHT
    slot = plot_w / n
    bw = min(64.0, slot * 0.6)
    top = max(loan["payment"]) or 1.0
    parts = [_axis_text(CHART_LEFT - 8, CHART_TOP + 9, es_compact(top)), _axis_text(CHART_LEFT - 8, CHART_TOP + h, "0")]
    for i in range(n):
        cx = CHART_LEFT + (i + 0.5) * slot
        cap_h = loan["principal"][i] / top * h
        int_h = loan["interest"][i] / top * h
        parts.append(f'<rect x="{cx - bw / 2:.1f}" y="{CHART_TOP + h - cap_h:.1f}" width="{bw:.1f}" height="{cap_h:.1f}" fill="{CHART_COLORS["capital"]}"/>')
        parts.append(f'<rect x="{cx - bw / 2:.1f}" y="{CHART_TOP + h - cap_h - int_h:.1f}" width="{bw:.1f}" height="{int_h:.1f}" fill="{CHART_COLORS["interest"]}"/>')
        parts.append(_axis_text(cx, height - 5, f"año {i + 1}", "middle"))
    return _svg(height, "Cuota de cada año del crédito dividida en capital e intereses.", "".join(parts))


def chart_costs(e: Evaluation) -> str:
    costs, revenue = e.solidity["costs"], list(e.inputs.revenue)
    n = len(revenue)
    h = 150
    height = CHART_TOP + h + 24
    plot_w = CHART_W - CHART_LEFT - CHART_RIGHT
    slot = plot_w / n
    bw = min(64.0, slot * 0.6)
    totals = [sum(costs[k][i] for k, _, _ in COST_LINES) for i in range(n)]
    top = max(*revenue, *totals, 1.0)
    parts = [_axis_text(CHART_LEFT - 8, CHART_TOP + 9, es_compact(top)), _axis_text(CHART_LEFT - 8, CHART_TOP + h, "0")]
    for i in range(n):
        cx = CHART_LEFT + (i + 0.5) * slot
        base = 0.0
        for key, _, color in COST_LINES:
            v = costs[key][i]
            parts.append(
                f'<rect x="{cx - bw / 2:.1f}" y="{CHART_TOP + h - (base + v) / top * h:.1f}" width="{bw:.1f}" '
                f'height="{v / top * h:.1f}" fill="{CHART_COLORS[color]}"/>'
            )
            base += v
        yr = CHART_TOP + h - revenue[i] / top * h
        parts.append(f'<line x1="{cx - bw / 2 - 5:.1f}" x2="{cx + bw / 2 + 5:.1f}" y1="{yr:.1f}" y2="{yr:.1f}" class="sales"/>')
        parts.append(_axis_text(cx, height - 5, f"año {i + 1}", "middle"))
    return _svg(height, "Costos de cada año por línea, frente a las ventas (línea punteada).", "".join(parts))


def chart_value(e: Evaluation) -> str:
    value = e.solidity["value"]
    n = len(value["business"]) - 1
    h = 130
    height = CHART_TOP + h + 24
    plot_w = CHART_W - CHART_LEFT - CHART_RIGHT
    series = value["business"] + value["business_real"]
    lo, hi = min(series), max(series)
    span = (hi - lo) or 1.0
    x = lambda t: CHART_LEFT + t / n * plot_w  # noqa: E731
    y = lambda v: CHART_TOP + h - (v - lo) / span * h  # noqa: E731
    def line(values: list[float]) -> str:
        return " ".join(f"{'M' if t == 0 else 'L'}{x(t):.1f},{y(v):.1f}" for t, v in enumerate(values))
    parts = [_axis_text(CHART_LEFT - 8, y(hi) + 4, es_compact(hi))]
    if hi != lo:
        parts.append(_axis_text(CHART_LEFT - 8, y(lo) + 4, es_compact(lo)))
    parts.append(f'<path d="{line(value["business"])}" fill="none" stroke="{CHART_COLORS["line"]}" stroke-width="1.8"/>')
    parts.append(f'<path d="{line(value["business_real"])}" fill="none" stroke="{CHART_COLORS["real"]}" stroke-width="1.8" stroke-dasharray="5 3"/>')
    for t in range(n + 1):
        parts.append(f'<circle cx="{x(t):.1f}" cy="{y(value["business"][t]):.1f}" r="3" fill="{CHART_COLORS["line"]}"/>')
        parts.append(f'<circle cx="{x(t):.1f}" cy="{y(value["business_real"][t]):.1f}" r="3" fill="{CHART_COLORS["real"]}"/>')
        parts.append(_axis_text(x(t), height - 5, "hoy" if t == 0 else f"año {t}", "middle"))
    return _svg(height, "Valor del negocio al cierre de cada año, a precios de cada año y a precios del año 1.", "".join(parts))


def chart_inflation(e: Evaluation) -> str:
    rows = e.solidity["inflation"]
    h = 130
    height = CHART_TOP + h + 24
    values = [v for r in rows for v in (r["npv_rates_as_stated"], r["npv_rates_adjusted"]) if v is not None]
    lo, hi = min(values), max(values)
    pad = ((hi - lo) or abs(hi) or 1.0) * 0.1
    inset = 30.0
    plot_w = CHART_W - CHART_LEFT - CHART_RIGHT - 2 * inset
    x = lambda i: CHART_LEFT + inset + i / (len(rows) - 1) * plot_w  # noqa: E731
    y = lambda v: CHART_TOP + h - (v - (lo - pad)) / (hi - lo + 2 * pad) * h  # noqa: E731
    def line(key: str) -> str:
        pen, out = "M", []
        for i, r in enumerate(rows):
            if r[key] is None:
                pen = "M"
                continue
            out.append(f"{pen}{x(i):.1f},{y(r[key]):.1f}")
            pen = "L"
        return " ".join(out)
    parts = [_axis_text(CHART_LEFT - 8, y(hi) + 4, es_compact(hi))]
    if hi != lo:
        parts.append(_axis_text(CHART_LEFT - 8, y(lo) + 4, es_compact(lo)))
    if lo < 0 < hi:
        parts.append(f'<line x1="{CHART_LEFT}" x2="{CHART_W - CHART_RIGHT}" y1="{y(0):.1f}" y2="{y(0):.1f}" class="zero"/>')
    parts.append(f'<path d="{line("npv_rates_as_stated")}" fill="none" stroke="{CHART_COLORS["line"]}" stroke-width="1.8"/>')
    parts.append(f'<path d="{line("npv_rates_adjusted")}" fill="none" stroke="{CHART_COLORS["real"]}" stroke-width="1.8" stroke-dasharray="5 3"/>')
    for i, r in enumerate(rows):
        parts.append(f'<circle cx="{x(i):.1f}" cy="{y(r["npv_rates_as_stated"]):.1f}" r="3" fill="{CHART_COLORS["line"]}"/>')
        if r["npv_rates_adjusted"] is not None:
            parts.append(f'<circle cx="{x(i):.1f}" cy="{y(r["npv_rates_adjusted"]):.1f}" r="3" fill="{CHART_COLORS["real"]}"/>')
        shift = r["shift"] * 100
        sign = "+" if shift > 0 else ("\u2212" if shift < 0 else "")
        parts.append(_axis_text(x(i), height - 5, f"{sign}{abs(shift):.0f} p. p.", "middle"))
    return _svg(height, "Valor presente neto si la inflación de cada año fuera más alta o más baja.", "".join(parts))


def landing_plan_charts() -> str:
    q, e = questionnaire_example()
    cur = e.currency
    loan = e.solidity["loan"]
    low_month = e.metrics["peak_funding_month"]
    cards = [
        (
            "Mes a mes",
            "Las ventas siguen la estacionalidad que declaras y la caja acumulada muestra cuándo hace falta más dinero.",
            chart_monthly(e),
            "",
            f"Punto más bajo de la caja: {'el mes ' + str(low_month) if low_month else 'el mes 0, la compra inicial de activos'}, con "
            f"{es_money(float(e.metrics['peak_funding_need_monthly']), cur)}."
            + (" Este ejemplo no declara estacionalidad: con pesos por mes, las barras suben y bajan dentro de cada año." if not q.market.seasonality else ""),
        ),
        (
            "Crédito: capital, intereses y cuota",
            "Cada barra es la cuota de un año. La parte clara es capital y la naranja, intereses.",
            chart_amortization(e),
            _legend([("capital", "capital"), ("intereses", "interest")]),
            f"Préstamo de {es_money(loan['disbursed'], cur)} a {es_decimal(loan['rate'] * 100)} % efectivo anual; cuota anual de {es_money(loan['payment'][0], cur)}.",
        ),
        (
            "A dónde va el dinero de las ventas",
            "Cada barra reparte los costos del año. Si queda por debajo de la línea punteada, que son las ventas, el año gana.",
            chart_costs(e),
            _legend([(name, color) for _, name, color in COST_LINES]),
            "",
        ),
        (
            "Valor del negocio en el tiempo",
            "Lo que valen, al cierre de cada año, los flujos que vienen después. La línea punteada le quita el efecto de que los precios suben.",
            chart_value(e),
            _legend([("a precios de cada año", "line"), ("a precios del año 1", "real")]),
            "",
        ),
        (
            "Qué pasa si la inflación es distinta",
            "Valor presente neto si la inflación de cada año fuera unos puntos más alta o más baja. Con tus tasas, solo se mueven los flujos; con tasas ajustadas, también el retorno exigido y el crédito.",
            chart_inflation(e),
            _legend([("tasas como las indicaste", "line"), ("tasas que se mueven con la inflación", "real")]),
            "",
        ),
    ]
    out = []
    for title, lead, svg, legend, caption in cards:
        extra = f'<p class="plan-cap">{caption}</p>' if caption else ""
        out.append(
            f'      <figure class="plan-card"><h3>{title}</h3><p>{lead}</p>{svg}{legend}{extra}</figure>'
        )
    return "\n".join(out)


# ---------------------------------------------------------------------- case docs


def case_summary(case: Case) -> str:
    retrospective = (
        " (retrospective: figures published after the price date are used)"
        if case.information_as_of > case.price_date
        else ""
    )
    return "\n".join(
        [
            "| | |",
            "|---|---|",
            f"| Price date | {case.price_date} |",
            f"| Information as of | {case.information_as_of}{retrospective} |",
            f"| Currency and basis | {case.currency}, {case.price_basis} |",
            f"| Share unit | {case.share_unit} |",
            f"| Cost of equity path | {case.wacc_path} |",
            f"| Case file | [`data/cases/{case.case_id}.yaml`](../../data/cases/{case.case_id}.yaml) |",
            "| Sources | [`data/sources/sources.yaml`](../../data/sources/sources.yaml) |",
        ]
    )


def _converted(case: Case, name: str, datum: Datum) -> str:
    if datum.divide_by is None or name not in case.inputs:
        return ""
    value = case.value(name)
    shown = f"{value:,.3f}" if abs(value) < 10 else money(value)
    suffix = " per share" if name == "price_per_share" else " M"
    return f"{case.currency} {shown}{suffix}"


def case_facts(case: Case) -> str:
    sources = load_sources()
    lines = ["| Figure | As reported | In case units | Source | Locator |", "|---|---:|---:|---|---|"]
    for section in (case.inputs, case.context):
        for name, datum in section.items():
            if datum.kind != "fact":
                continue
            pending = " (pending verification)" if datum.status == "pending" else ""
            lines.append(
                f"| {label(name)}{pending} | {quantity(datum.value, datum.unit)} | {_converted(case, name, datum)} "
                f"| {sources[datum.source].title} | {datum.locator} |"
            )
    return "\n".join(lines)


def reference_levels(case: Case) -> dict[str, str]:
    """FY2023 levels computed from the reported figures, shown next to the assumptions."""
    c = {name: datum.value for name, datum in case.context.items()}
    revenue = case.inputs["revenue_base"].value
    if case.case_id == "ecopetrol_fy2023":
        fx = case.value("fx_cop_per_usd_avg_2023")
        capex = (c["purchase_of_ppe_fy2023"] + c["purchase_of_exploration_assets_fy2023"]) / fx
        return {
            "ebitda_margin_pct": f"{(c['operating_profit_fy2023'] + c['depreciation_amortisation_fy2023']) / revenue:.1%} (operating profit plus depreciation and amortisation)",
            "da_pct_of_revenue": f"{c['depreciation_amortisation_fy2023'] / revenue:.1%}",
            "capex_annual": f"USD {money(capex)} M (property, plant and equipment plus exploration assets, at the average rate)",
        }
    if case.case_id == "ypf_fy2023":
        depreciation = c["depreciation_ppe_fy2023"] + c["depreciation_right_of_use_fy2023"]
        return {
            "ebitda_margin_pct": f"{(c['operating_result_fy2023'] + depreciation + c['impairment_fy2023']) / revenue:.1%} (operating result plus depreciation and impairment)",
            "da_pct_of_revenue": f"{depreciation / revenue:.1%}",
            "capex_annual": f"USD {money(c['purchases_of_ppe_and_intangibles_fy2023'])} M",
        }
    if case.case_id == "walmex_fy2023":
        return {
            "ebitda_margin_pct": f"{c['ebitda_fy2023'] / revenue:.2%}",
            "da_pct_of_revenue": f"{c['depreciation_amortisation_fy2023'] / revenue:.2%}",
        }
    return {}


def case_assumptions(case: Case) -> str:
    reference = reference_levels(case)
    lines = ["| Assumption | Value | FY2023 level from the filing | Note |", "|---|---:|---|---|"]
    for name, datum in case.inputs.items():
        if datum.kind == "assumption":
            lines.append(
                f"| {label(name)} | {quantity(datum.value, datum.unit)} | {reference.get(name, '')} | {datum.note} |"
            )
    spread = case.value("sovereign_default_spread_pct")
    lines.append(
        f"| Cost of debt | {case.value('risk_free_rate_pct') + spread:.2f}% | | "
        "Risk-free rate plus the sovereign default spread (both facts above). It prices the sovereign's credit risk, not the company's. |"
    )
    return "\n".join(lines)


def case_output(case: Case, r: CaseResult) -> str:
    cur = case.currency
    path = "risk-free + beta x total ERP" if case.wacc_path == "A" else "risk-free + beta x mature ERP + CRP"
    rows = [
        ("Market capitalisation", f"{cur} {money(r.market_cap)} M"),
        ("Debt / (debt + equity), market values", f"{r.debt_to_total_capital_pct:.1f}%"),
        ("Levered beta", f"{r.wacc.components['beta_levered']:.3f}"),
        (f"Cost of equity (Path {case.wacc_path}: {path})", f"{r.wacc.cost_of_equity_pct:.2f}%"),
        ("After-tax cost of debt", f"{r.wacc.cost_of_debt_after_tax_pct:.2f}%"),
        ("WACC, U.S. dollars", f"{r.wacc.wacc_pct:.2f}%"),
    ]
    if "inflation_rate_currency_pct" in case.inputs:
        rows.append((f"Discount rate restated in {cur}", f"{r.discount_rate_pct:.2f}%"))
    rows += [
        (f"Free cash flow, years 1 to 5 ({cur} M)", "; ".join(money(f) for f in r.fcf)),
        ("Present value of explicit cash flows", f"{cur} {money(r.dcf.explicit_period_pv)} M"),
        (f"Present value of terminal value (`{r.dcf.method}`)", f"{cur} {money(r.dcf.terminal_value_pv)} M"),
        ("Enterprise value", f"{cur} {money(r.dcf.enterprise_value)} M"),
        ("Net debt", f"{cur} {money(r.dcf.net_debt)} M"),
    ]
    if r.non_controlling_interests:
        rows += [
            ("Equity value before minorities", f"{cur} {money(r.dcf.equity_value)} M"),
            ("Non-controlling interests (book value)", f"{cur} {money(r.non_controlling_interests)} M"),
        ]
    decimals = 3 if abs(r.value_per_share) < 10 else 2
    rows += [
        ("Equity value to shareholders", f"{cur} {money(r.equity_value_to_shareholders)} M"),
        ("**Value per share (model output)**", f"**{cur} {r.value_per_share:.{decimals}f}**"),
        *(
            [(f"**Value per ADS ({r.shares_per_ads:g} x value per share)**", f"**{cur} {r.value_per_ads:.2f}**")]
            if r.value_per_ads is not None else []
        ),
        ("Terminal value as a share of enterprise value", f"{r.terminal_value_share_of_ev:.1%}"),
    ]
    return "\n".join(["| Output | Value |", "|---|---:|", *[f"| {name} | {value} |" for name, value in rows]])


def _variant(case: Case, **changes: float) -> CaseResult:
    variant = case.model_copy(deep=True)
    for name, value in changes.items():
        variant.inputs[name].value = value
    return evaluate_case(variant)


def case_sensitivity(case: Case, r: CaseResult) -> str:
    cur = case.currency
    if case.case_id == "ecopetrol_fy2023":
        c = {name: datum.value for name, datum in case.context.items()}
        revenue = case.inputs["revenue_base"].value
        margin = round((c["operating_profit_fy2023"] + c["depreciation_amortisation_fy2023"]) / revenue * 100, 1)
        da = round(c["depreciation_amortisation_fy2023"] / revenue * 100, 1)
        alt = _variant(case, ebitda_margin_pct=margin, da_pct_of_revenue=da)
        return "\n".join(
            [
                "| EBITDA margin | D&A | Value per ordinary share |",
                "|---:|---:|---:|",
                f"| {case.value('ebitda_margin_pct'):g}% (scenario) | {case.value('da_pct_of_revenue'):g}% | {cur} {r.value_per_share:.3f} |",
                f"| {margin:g}% (FY2023 level) | {da:g}% | {cur} {alt.value_per_share:.3f} |",
            ]
        )
    if case.case_id == "ypf_fy2023":
        c = {name: datum.value for name, datum in case.context.items()}
        revenue = case.inputs["revenue_base"].value
        depreciation = c["depreciation_ppe_fy2023"] + c["depreciation_right_of_use_fy2023"]
        margin = round((c["operating_result_fy2023"] + depreciation + c["impairment_fy2023"]) / revenue * 100, 1)
        da = round(depreciation / revenue * 100, 1)
        lines = ["| Changed assumption | Terminal value method chosen | Value per share |", "|---|---|---:|"]
        for capex in (5_000, 4_000, 3_000):
            v = _variant(case, capex_annual=capex)
            tag = " (scenario)" if capex == case.value("capex_annual") else ""
            lines.append(f"| Capital expenditure {cur} {money(capex)} M a year{tag} | `{v.dcf.method}` | {cur} {v.value_per_share:.2f} |")
        v = _variant(case, ebitda_margin_pct=margin, da_pct_of_revenue=da)
        lines.append(f"| Margin {margin:g}% and D&A {da:g}% (FY2023 levels) | `{v.dcf.method}` | {cur} {v.value_per_share:.2f} |")
        return "\n".join(lines)
    lines = ["| Revenue growth | Value per share |", "|---:|---:|"]
    for growth in (3.0, 5.0, 7.0, 9.0, 12.0):
        v = _variant(case, revenue_growth_pct=growth)
        tag = " (scenario)" if growth == case.value("revenue_growth_pct") else ""
        lines.append(f"| {growth:g}%{tag} | {cur} {v.value_per_share:.2f} |")
    return "\n".join(lines)


def _price_note(case: Case, r: CaseResult) -> str:
    decimals = 3 if abs(r.value_per_share) < 10 else 2
    return (
        f"- For comparison, the market price per share on the price date was {case.currency} "
        f"{r.price_per_share:.{decimals}f}. That is a fact from the table of facts, not an output of the model."
    )


def case_notes(case: Case, r: CaseResult) -> str:
    return _case_notes(case, r) + "\n" + _price_note(case, r)


def _case_notes(case: Case, r: CaseResult) -> str:
    cur = case.currency
    if case.case_id == "ecopetrol_fy2023":
        ratio = case.context["shares_per_ads"].value
        ads = case.context["ads_price_usd"].value
        implied = ads * case.value("fx_cop_per_usd_2023_12_29") / case.inputs["price_per_share"].value
        per_share = r.non_controlling_interests / case.value("shares_outstanding_m")
        return "\n".join(
            [
                f"- One ADS is {ratio:g} ordinary shares, so the output is USD {r.value_per_ads:.2f} per ADS, against an "
                f"ADS close of USD {ads:.2f} on the price date. The two prices and the exchange rate imply {implied:.1f} "
                "shares per ADS.",
                f"- Minority interests are deducted at book value: USD {per_share:.3f} per share. Their fair value has not been estimated.",
                f"- The terminal growth rate ({case.value('terminal_growth_pct'):g}%) is below the risk-free rate ({case.value('risk_free_rate_pct'):g}%).",
            ]
        )
    if case.case_id == "ypf_fy2023":
        positive = [f for f in r.fcf if f > 0]
        capex = case.value("capex_annual")
        ratios = [capex / d for d in r.depreciation]
        return "\n".join(
            [
                f"- Enterprise value ({cur} {money(r.dcf.enterprise_value)} M) is below net debt ({cur} {money(r.dcf.net_debt)} M), so equity is negative.",
                f"- Capital expenditure is held flat at {cur} {money(capex)} M, between {min(ratios):.1f} and {max(ratios):.1f} times the assumed "
                "depreciation, in every explicit year and implicitly in the terminal value.",
                f"- The terminal cash flow is the mean of the {len(positive)} positive explicit years ({cur} {money(sum(positive) / len(positive))} M). "
                "The `two_stage` method discards the negative years and has no fade period.",
                f"- The discount rate is {r.wacc.wacc_pct:.1f}%. The cost of equity is {r.wacc.cost_of_equity_pct:.1f}%, of which "
                f"{case.value('country_risk_premium_pct'):g} points are the country risk premium.",
            ]
        )
    us, mx = case.value("inflation_rate_currency_pct"), case.value("inflation_case_currency_pct")
    risk_free_local = ((1 + case.value("risk_free_rate_pct") / 100) * (1 + mx / 100) / (1 + us / 100) - 1) * 100
    return "\n".join(
        [
            "```",
            f"rate_{cur} = (1 + rate_USD) x (1 + inflation_{cur}) / (1 + inflation_USD) - 1",
            f"         = {1 + r.wacc.wacc_pct / 100:.4f} x {1 + mx / 100:.2f} / {1 + us / 100:.2f} - 1 = {r.discount_rate_pct:.2f}%",
            "```",
            "",
            f"- The terminal growth rate ({case.value('terminal_growth_pct'):g}%) is below the peso equivalent of the risk-free rate ({risk_free_local:.1f}%).",
            f"- Net debt is lease liabilities less cash: {cur} {money(r.dcf.net_debt)} M.",
        ]
    )


def case_references(case: Case) -> str:
    r = evaluate_case(case)
    lines = [
        "| Figure quoted in release v0.2 | Value | Model output in the same unit | Why it is unverified |",
        "|---|---:|---:|---|",
    ]
    for name, datum in case.references.items():
        same = ""
        if "per ADS" in datum.unit and r.value_per_ads is not None:
            same = f"{case.currency} {r.value_per_ads:.2f} per ADS ({r.value_per_ads / datum.value - 1:+.1%})"
        elif "per share" in datum.unit:
            same = f"{case.currency} {r.value_per_share:.2f} per share ({r.value_per_share / datum.value - 1:+.1%})"
        lines.append(f"| {label(name)} | {quantity(datum.value, datum.unit)} | {same} | {datum.note} |")
    lines += [
        "",
        "These figures are not used in any calculation and are not evidence of accuracy: the reports behind them "
        "have not been located. The column in the middle only puts the model's output in the same unit.",
    ]
    return "\n".join(lines)


def case_blocks(case_id: str) -> dict[str, str]:
    case = load_case(case_id)
    result = evaluate_case(case)
    return {
        "summary": case_summary(case),
        "facts": case_facts(case),
        "assumptions": case_assumptions(case),
        "output": case_output(case, result),
        "notes": case_notes(case, result),
        "sensitivity": case_sensitivity(case, result),
        "references": case_references(case),
    }


# -------------------------------------------------------------- questionnaire


QUESTIONNAIRE_EXAMPLE = "examples/questionnaire_lunch_shop_co.json"
QUESTIONNAIRE_ITERATIONS = 2000
QUESTIONNAIRE_SEED = 2026


def mark(datum: Datum, text: str) -> str:
    """A value followed by (a) when it is an assumption rather than a sourced fact."""
    return f"{text} (a)" if datum.kind == "assumption" else text


def percent(value: float, digits: int = 1) -> str:
    return f"{value * 100:.{digits}f}%"


def questionnaire_country_table() -> str:
    lines = [
        "| Country | Currency | Minimum wage, month | Corporate tax | Tax losses carried forward "
        "| Expected inflation by year, then long run | Latest inflation "
        "| Employer cost factor | Lives: buildings / machinery / furniture / vehicles / computers "
        "| Small-business loan rate | New firms alive at 5 years |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for code in list_country_packs():
        p = load_country_pack(code)
        lives = " / ".join(
            mark(p.depreciation_years[c], f"{p.depreciation_years[c].value:g}") for c in ASSET_CLASSES
        )
        lending = p.small_business_lending_rate
        latest = p.latest_inflation
        path = [mark(d, f"{year}: {percent(d.value)}") for year, d in sorted(p.expected_inflation_path.items())]
        inflation = "; ".join([*path, mark(p.expected_inflation, ("then " if path else "") + percent(p.expected_inflation.value))])
        tax = mark(p.corporate_tax_rate, percent(p.corporate_tax_rate.value))
        if p.corporate_tax_schedule:
            tax += "; " + "; ".join(
                mark(d, f"{year}: {percent(d.value)}") for year, d in sorted(p.corporate_tax_schedule.items())
            )
        losses = p.tax_loss_carryforward
        losses_text = "not stated" if losses is None else (
            losses.describe() + (" (a)" if losses.kind == "assumption" else "")
        )
        lines.append(
            f"| {p.name} | {p.currency} | {mark(p.minimum_wage_monthly, number(p.minimum_wage_monthly.value))} "
            f"| {tax} | {losses_text} "
            f"| {inflation} "
            f"| {percent(latest.value, 2) + ' (' + latest.as_of.strftime('%b %Y') + ')' if latest else 'n/a'} "
            f"| {mark(p.employer_cost_factor, f'{p.employer_cost_factor.value:.4f}')} | {lives} "
            f"| {mark(lending, percent(lending.value, 2)) if lending else 'n/a'} "
            f"| {percent(p.survival[5].value) if 5 in p.survival else 'no official figure found'} |"
        )
    lines.append("")
    lines.append(
        "(a) marks an assumption: a figure built or chosen by this project, with its reasoning in the country "
        "file. Everything else is a fact with source, locator and date in `data/countries/` and "
        "`data/sources/sources.yaml`. Country files reviewed on "
        + ", ".join(sorted({str(load_country_pack(c).reviewed) for c in list_country_packs()})) + "."
    )
    return "\n".join(lines)


def questionnaire_example() -> tuple[Questionnaire, Evaluation]:
    # An input, read from the repository itself even when the documents are rendered elsewhere.
    source = Path(__file__).resolve().parents[1] / QUESTIONNAIRE_EXAMPLE
    q = Questionnaire(**json.loads(source.read_text(encoding="utf-8")))
    return q, evaluate(q, iterations=QUESTIONNAIRE_ITERATIONS, seed=QUESTIONNAIRE_SEED)


def questionnaire_example_central() -> str:
    q, e = questionnaire_example()
    m, plan = e.metrics, e.plan
    n = q.horizon_years
    head = "| | " + " | ".join(f"Year {t}" for t in range(n + 1)) + " |"
    rule = "|---|" + "---:|" * (n + 1)

    def row(name: str, values: list[float], first: str = "") -> str:
        cells = ([first] if len(values) == n else []) + [money(v) for v in values]
        return f"| {name} | " + " | ".join(cells) + " |"

    lines = [
        f"Amounts in {e.currency}, nominal. Engine output for the answers in `{QUESTIONNAIRE_EXAMPLE}`.",
        "",
        head,
        rule,
        row("Units sold", e.units),
        row("Revenue", list(e.inputs.revenue)),
        row("Operating profit", plan.statement.operating_profit),
        row("Capital expenditure", plan.cash_flow.capital_expenditure),
        row("Free cash flow", plan.cash_flow.free_cash_flow),
        "",
        "| Central case | |",
        "|---|---:|",
        f"| Net present value at the cost of capital ({percent(m['wacc'], 2)}) | {money(m['net_present_value'])} |",
        f"| Present value of the owners' flows at their required return | {money(m['owners_net_present_value'])} |",
        f"| Initial outlay (assets plus first-year working capital) | {money(m['initial_outlay'])} |",
        f"| Largest cumulative cash shortfall | {money(m['peak_funding_need'])} |",
        f"| Year in which cumulative cash flow turns positive | {m['payback_year'] if m['payback_year'] else 'not within the horizon'} |",
        f"| Units to cover first-year fixed costs | {money(m['break_even_units_year1'])} |",
        f"| Units sold in year 1 | {money(m['units_year1'])} ({m['units_per_day_year1']:.1f} a day) |",
        f"| Share of the value that comes after year {n} | {percent(m['terminal_value_share'])} |",
        f"| Net present value weighted by the survival of new firms | {money(m['survival_weighted_npv'])} |",
    ]
    return "\n".join(lines)


def questionnaire_example_uncertainty() -> str:
    _, e = questionnaire_example()
    s = e.simulation
    pct = s["npv_percentiles"]
    lines = [
        f"{s['iterations']:,} simulated cases, seed {QUESTIONNAIRE_SEED}. Amounts in {e.currency}.",
        "",
        "| Net present value | |",
        "|---|---:|",
        f"| 5th percentile | {money(pct['p5'])} |",
        f"| 25th percentile | {money(pct['p25'])} |",
        f"| Median | {money(pct['p50'])} |",
        f"| 75th percentile | {money(pct['p75'])} |",
        f"| 95th percentile | {money(pct['p95'])} |",
        f"| Mean | {money(s['npv_mean'])} |",
        f"| Share of cases with a positive value | {percent(s['share_npv_positive'])} "
        f"(95% interval {percent(s['share_npv_positive_interval'][0])} to "
        f"{percent(s['share_npv_positive_interval'][1])}) |",
        f"| Share of cases in which the owners earn more than their required return | {percent(s['share_owners_npv_positive'])} |",
        "",
        "| Driver, one at a time | Low | High | Net present value at low | at high |",
        "|---|---:|---:|---:|---:|",
    ]
    lines += [f"| {r.driver} | {r.low} | {r.high} | {money(r.npv_low)} | {money(r.npv_high)} |" for r in e.sensitivity]
    return "\n".join(lines)


def questionnaire_example_checks() -> str:
    _, e = questionnaire_example()
    lines = ["| Level | Check | Reference |", "|---|---|---|"]
    lines += [f"| {c.level} | {c.message} | {c.reference or ''} |" for c in e.checks]
    lines += ["", "| Country parameter used | Value | Kind | Source or reasoning |", "|---|---:|---|---|"]
    lines += [f"| `{x.name}` | {x.value:g} {x.unit} | {x.kind} | {x.source or x.note or ''} |" for x in e.ledger]
    return "\n".join(lines)


def questionnaire_figures() -> dict:
    q, e = questionnaire_example()
    return {
        "example": QUESTIONNAIRE_EXAMPLE,
        "iterations": QUESTIONNAIRE_ITERATIONS,
        "seed": QUESTIONNAIRE_SEED,
        "currency": e.currency,
        "metrics": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in e.metrics.items()},
        "simulation": json.loads(json.dumps(e.simulation), parse_float=lambda x: round(float(x), 6)),
        "country_defaults": {
            code: {
                name: {"value": d.value, "unit": d.unit, "kind": d.kind, "source": d.source, "as_of": str(d.as_of) if d.as_of else None}
                for name, d in load_country_pack(code).data().items()
            }
            for code in list_country_packs()
        },
    }


# -------------------------------------------------------------------- figures.json


def figures() -> dict:
    wacc, mc = sample_monte_carlo()
    waccs = sample_wacc()
    cases = {}
    for case_id in CASE_DOCUMENTS:
        case = load_case(case_id)
        r = evaluate_case(case)
        cases[case_id] = {
            "company": case.company,
            "currency": case.currency,
            "price_date": str(case.price_date),
            "information_as_of": str(case.information_as_of),
            "inputs": {
                name: {
                    "value_in_case_units": round(case.value(name), 6),
                    "kind": datum.kind,
                    "status": datum.status,
                    "source": datum.source,
                }
                for name, datum in case.inputs.items()
            },
            "outputs": {
                "market_cap": round(r.market_cap, 2),
                "debt_to_total_capital_pct": round(r.debt_to_total_capital_pct, 4),
                "cost_of_equity_pct": round(r.wacc.cost_of_equity_pct, 4),
                "wacc_usd_pct": round(r.wacc.wacc_pct, 4),
                "discount_rate_pct": round(r.discount_rate_pct, 4),
                "fcf": [round(f, 2) for f in r.fcf],
                "terminal_value_method": r.dcf.method,
                "enterprise_value": round(r.dcf.enterprise_value, 2),
                "net_debt": round(r.dcf.net_debt, 2),
                "non_controlling_interests": round(r.non_controlling_interests, 2),
                "equity_value_to_shareholders": round(r.equity_value_to_shareholders, 2),
                "value_per_share": round(r.value_per_share, 6),
                "terminal_value_share_of_ev": round(r.terminal_value_share_of_ev, 4),
            },
            "market_price_per_share": round(r.price_per_share, 6),
            "unverified_references": {name: datum.value for name, datum in case.references.items()},
        }
    return {
        "note": "Generated by scripts/generate_docs.py. Outputs are model results under the stated inputs, not forecasts.",
        "default_wacc_sample": {
            "beta_unlevered": SAMPLE_BETA,
            "debt_to_total_capital_pct": SAMPLE_DEBT_PCT,
            "countries": {
                country.value: {
                    "wacc_pct": round(waccs[country].wacc_pct, 4),
                    "cost_of_equity_pct": round(waccs[country].cost_of_equity_pct, 4),
                }
                for country, *_ in TABLE_COUNTRIES
            },
        },
        "monte_carlo_sample": {
            "mode": "project NPV over the explicit horizon, no terminal value",
            "flows": SAMPLE_FLOWS,
            "initial_investment": SAMPLE_INVESTMENT,
            "iterations": SAMPLE_ITERATIONS,
            "wacc_pct": round(wacc.wacc_pct, 4),
            "vpn_mean": round(mc.vpn_mean, 4),
            "vpn_p05": round(mc.vpn_p05, 4),
            "vpn_p50": round(mc.vpn_p50, 4),
            "vpn_p95": round(mc.vpn_p95, 4),
            "prob_vpn_positive": round(mc.prob_exito_vpn_positivo(), 4),
            "tir_mean_over_unique_samples": round(mc.summary()["tir_proyecto"]["mean"], 4),
            "share_without_unique_tir": round(mc.share_without_unique_tir, 4),
        },
        "cases": cases,
        "questionnaire": questionnaire_figures(),
    }


# ---------------------------------------------------------------------------- main


def targets() -> dict[str, dict[str, str]]:
    blocks = {
        "README.md": {"default-wacc-table": readme_wacc_table(), "quickstart": readme_quickstart()},
        "docs/methodology.md": {"defaults-table": methodology_defaults_table()},
        "landing/index.html": {
            "country-rows": landing_country_rows(),
            "country-data": landing_country_data(),
            "wacc-rows": landing_wacc_rows(),
            "python-sample": landing_python_sample(),
            "sample-output": landing_sample_output(),
            "country-loop": landing_country_loop(),
            "api-response": landing_api_response(),
            "plan-charts": landing_plan_charts(),
        },
    }
    for case_id, document in CASE_DOCUMENTS.items():
        blocks[document] = case_blocks(case_id)
    blocks["docs/questionnaire.md"] = {
        "country-defaults": questionnaire_country_table(),
        "example-central": questionnaire_example_central(),
        "example-uncertainty": questionnaire_example_uncertainty(),
        "example-checks": questionnaire_example_checks(),
    }
    return blocks


def render() -> dict[str, str]:
    """New content of every generated file, keyed by path relative to the project root."""
    rendered = {}
    for path, blocks in targets().items():
        text = (ROOT / path).read_text(encoding="utf-8")
        present = set(re.findall(r"<!-- BEGIN GENERATED: ([^ ]+) -->", text))
        if present != set(blocks):
            raise SystemExit(
                f"{path}: generated blocks in the file {sorted(present)} differ from the registered ones {sorted(blocks)}"
            )
        for name, body in blocks.items():
            text = replace_block(text, name, body, path)
        rendered[path] = text
    rendered["docs/generated/figures.json"] = json.dumps(figures(), indent=2, ensure_ascii=False) + "\n"
    return rendered


def main(argv: list[str] | None = None) -> int:
    check = "--check" in (sys.argv[1:] if argv is None else argv)
    stale = []
    for path, text in render().items():
        target = ROOT / path
        current = target.read_text(encoding="utf-8") if target.exists() else None
        if current == text:
            continue
        stale.append(path)
        if not check:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
    if check and stale:
        print("Out of date (run `python scripts/generate_docs.py`):")
        for path in stale:
            print(f"  {path}")
        return 1
    print("Regenerated: " + (", ".join(stale) if stale else "nothing to do") if not check else "All generated blocks are up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
