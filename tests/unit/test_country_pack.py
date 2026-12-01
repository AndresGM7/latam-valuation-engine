"""Country packs: the structure every pack must have, and the packs shipped in data/countries/."""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from src.core.canvas.country import (
    ASSET_CLASSES,
    list_country_packs,
    load_country_pack,
)
from src.core.valuation.cases import Datum, load_sources

from .canvas_fixtures import assumed, make_pack


class TestStructure:
    def test_a_pack_needs_a_life_for_every_asset_class(self):
        lives = {c: assumed(10, "years") for c in ASSET_CLASSES if c != "vehicles"}
        with pytest.raises(ValidationError, match="vehicles"):
            make_pack(depreciation_years=lives)

    @pytest.mark.parametrize(
        ("field", "value", "message"),
        [
            ("corporate_tax_rate", 35.0, "ratio between 0 and 1"),
            ("employer_cost_factor", 0.5, "cannot be below 1"),
            ("minimum_wage_monthly", 0.0, "must be positive"),
            ("expected_inflation", 30.0, "must be a ratio"),
        ],
    )
    def test_values_outside_the_range_of_a_ratio_or_of_a_positive_amount_are_rejected(self, field, value, message):
        with pytest.raises(ValidationError, match=message):
            make_pack(**{field: assumed(value, "x")})

    def test_survival_cannot_rise_with_age(self):
        with pytest.raises(ValidationError, match="do not rise with age"):
            make_pack(survival={1: assumed(0.5, "share"), 2: assumed(0.6, "share")})

    def test_a_fact_without_source_locator_and_date_is_rejected(self):
        with pytest.raises(ValidationError, match="a fact needs"):
            Datum(value=1.0, unit="x", kind="fact", source="somewhere")

    def test_flat_view_names_every_datum(self):
        pack = make_pack(survival={5: assumed(0.4, "share")}, sales_per_business={"shops": assumed(1.0, "TST/year")})
        names = set(pack.data())
        assert {"minimum_wage_monthly", "depreciation_years.computers", "survival.5", "sales_per_business.shops"} <= names

    def test_unknown_country_lists_the_available_packs(self):
        with pytest.raises(ValueError, match="no country pack for 'ZZ'"):
            load_country_pack("ZZ")


SHIPPED = list_country_packs()


@pytest.mark.parametrize("code", SHIPPED)
class TestShippedPacks:
    def test_loads_and_declares_its_own_code(self, code):
        pack = load_country_pack(code)
        assert pack.country == code and len(pack.currency) == 3

    def test_every_cited_source_is_registered(self, code):
        assert load_country_pack(code).source_ids() <= set(load_sources())

    def test_every_fact_was_read_no_later_than_the_review_date(self, code):
        pack = load_country_pack(code)
        for name, datum in pack.data().items():
            if datum.kind == "fact":
                assert datum.as_of <= pack.reviewed, name
                assert load_sources()[datum.source].retrieved <= date.today(), name

    def test_the_parameters_that_drive_the_plan_are_sourced_or_explained(self, code):
        pack = load_country_pack(code)
        for name, datum in pack.data().items():
            assert datum.kind in ("fact", "assumption"), name
            assert datum.status == "verified", f"{name}: pending data must not ship as a default"

    def test_plausible_magnitudes(self, code):
        pack = load_country_pack(code)
        assert 0.10 <= pack.corporate_tax_rate.value <= 0.45
        assert 1.0 <= pack.employer_cost_factor.value <= 2.2
        assert all(1 <= pack.depreciation_years[c].value <= 100 for c in ASSET_CLASSES)


def test_six_latin_american_packs_are_shipped():
    assert SHIPPED == ["AR", "BR", "CL", "CO", "MX", "PE"]


class TestTaxSchedule:
    PACK = make_pack(corporate_tax_schedule={2027: assumed(0.25, "ratio"), 2029: assumed(0.20, "ratio")})

    def test_a_plan_without_a_first_year_starts_the_year_after_the_review(self):
        assert self.PACK.default_first_year == 2027

    def test_without_a_schedule_the_general_rate_applies_whatever_the_first_year(self):
        assert make_pack().tax_rates(2027, 2) == [0.30, 0.30]

    def test_each_year_takes_the_latest_scheduled_rate_not_after_it(self):
        # 2026 is before the schedule: general rate; 2027 and 2028: 25%; 2029 onwards: 20%
        assert self.PACK.tax_rates(2026, 5) == [0.30, 0.25, 0.25, 0.20, 0.20]

    def test_a_scheduled_rate_outside_zero_to_one_is_rejected(self):
        with pytest.raises(ValidationError, match="corporate_tax_schedule"):
            make_pack(corporate_tax_schedule={2027: assumed(25.0, "ratio")})


class TestShippedSpecifics:
    def test_chile_applies_the_legislated_schedule_when_the_first_year_is_known(self):
        chile = load_country_pack("CL")
        assert chile.tax_rates(2026, 5) == [0.27, 0.255, 0.24, 0.23, 0.23]
        assert chile.tax_rates(2030, 3) == [0.23, 0.23, 0.23]
        assert chile.tax_rates(chile.default_first_year, 3) == [0.255, 0.24, 0.23]

    def test_a_loan_rate_reference_exists_only_where_the_source_states_an_effective_annual_rate(self):
        offered = {code for code in SHIPPED if load_country_pack(code).small_business_lending_rate is not None}
        assert offered == {"CO", "PE"}
        for code in offered:
            assert "effective" in load_country_pack(code).small_business_lending_rate.unit
        for code in set(SHIPPED) - offered:
            assert any("No loan-rate reference" in note for note in load_country_pack(code).notes), code

    def test_colombia_uses_the_lowest_certified_line(self):
        colombia = load_country_pack("CO").small_business_lending_rate
        assert colombia.value == 0.2258
        assert all(text in colombia.note for text in ("28.23%", "39.91%", "58.96%"))
