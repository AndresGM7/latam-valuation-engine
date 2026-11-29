"""Tests for the EMBI dataset loader.

The real EMBI workbook is third-party data and is not distributed with the
repository. These tests exercise the loader against a SYNTHETIC workbook built
in a temporary directory. Its numbers are made up and say nothing about any
country's actual spread.
"""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest
from openpyxl import Workbook

from src.core.macro import embi as embi_module
from src.core.macro.embi import EMBIDataset, embi_for_country, load_embi
from src.core.settings import get_settings

N_DAYS = 45
FIRST_DAY = date(2024, 1, 1)
SYNTHETIC_COLUMNS = ["Global", "LATINO", "REP DOM", "Argentina", "Colombia", "Brasil"]


def _synthetic_value(column_index: int, day_index: int) -> float:
    return round(1.0 + column_index + 0.01 * day_index, 4)


@pytest.fixture
def synthetic_embi_path(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Serie Histórica"
    ws.append(["SYNTHETIC TEST FIXTURE - not real EMBI data"])
    ws.append(["Fecha", *SYNTHETIC_COLUMNS])
    for d in range(N_DAYS):
        ws.append(
            [FIRST_DAY + timedelta(days=d)]
            + [_synthetic_value(c, d) for c in range(len(SYNTHETIC_COLUMNS))]
        )
    path = tmp_path / "embi_synthetic.xlsx"
    wb.save(path)
    return path


@pytest.fixture
def configured_dataset(synthetic_embi_path, monkeypatch):
    """Point the EMBI_DATASET_PATH setting at the synthetic workbook."""
    monkeypatch.setenv("EMBI_DATASET_PATH", str(synthetic_embi_path))
    get_settings.cache_clear()
    monkeypatch.setattr(embi_module, "_singleton", None)
    yield synthetic_embi_path
    get_settings.cache_clear()


class TestEMBIDataset:
    def test_load_singleton(self, configured_dataset):
        ds = load_embi()
        assert isinstance(ds, EMBIDataset)
        assert load_embi() is ds

    def test_countries_listed(self, synthetic_embi_path):
        ds = EMBIDataset(synthetic_embi_path)
        assert ds.countries == ["REP_DOM", "Argentina", "Colombia", "Brasil"]

    def test_latest_returns_last_row_of_the_series(self, synthetic_embi_path):
        ds = EMBIDataset(synthetic_embi_path)
        reading = ds.latest("Argentina")
        assert reading is not None
        assert reading.as_of == FIRST_DAY + timedelta(days=N_DAYS - 1)
        assert reading.spread_pct == pytest.approx(_synthetic_value(3, N_DAYS - 1))
        assert ds.latest_date == FIRST_DAY + timedelta(days=N_DAYS - 1)

    def test_30d_moving_average(self, synthetic_embi_path):
        ds = EMBIDataset(synthetic_embi_path)
        r = ds.moving_average("Colombia", window_days=30)
        assert r is not None
        assert r.is_30d_avg
        expected = np.array([_synthetic_value(4, d) for d in range(N_DAYS - 30, N_DAYS)])
        assert r.spread_pct == pytest.approx(expected.mean())
        assert r.std_30d_pct == pytest.approx(expected.std(ddof=1))

    def test_historical_returns_pandas_series(self, synthetic_embi_path):
        ds = EMBIDataset(synthetic_embi_path)
        start = FIRST_DAY + timedelta(days=10)
        end = FIRST_DAY + timedelta(days=19)
        s = ds.historical("Brasil", start=start, end=end)
        assert isinstance(s, pd.Series)
        assert len(s) == 10
        assert s.name == "Brasil"

    def test_unknown_country_returns_none(self, synthetic_embi_path):
        ds = EMBIDataset(synthetic_embi_path)
        assert ds.latest("Atlantis") is None
        assert ds.moving_average("Atlantis") is None

    def test_embi_for_country_convenience(self, configured_dataset):
        r = embi_for_country("Argentina", window_days=30)
        assert r is not None
        assert r.is_30d_avg

    def test_missing_dataset_raises_with_instructions(self, tmp_path):
        with pytest.raises(FileNotFoundError, match="not distributed with this repository"):
            EMBIDataset(tmp_path / "absent.xlsx")

    def test_api_answers_503_when_dataset_is_absent(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient

        from src.api.main import app

        monkeypatch.setenv("EMBI_DATASET_PATH", str(tmp_path / "absent.xlsx"))
        get_settings.cache_clear()
        monkeypatch.setattr(embi_module, "_singleton", None)
        try:
            response = TestClient(app).get("/api/v1/valuation/embi")
        finally:
            get_settings.cache_clear()
        assert response.status_code == 503
        detail = response.json()["detail"]
        assert "not configured" in detail
        assert str(tmp_path) not in detail
