"""The wizard copies a few engine constants; these tests fail when the copies drift."""

import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from src.api.main import app
from src.core.canvas.workshop_2016 import WORKSHOP_2016_TABLES

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend" / "src"


def _object_literal(source: str, name: str) -> str:
    match = re.search(rf"export const {name}\b[^=]*=\s*\{{(.*?)\n\}};", source, re.S)
    assert match, f"{name} not found"
    return match.group(1)


def _entries(body: str) -> dict[str, dict[str, float]]:
    rows = re.findall(r"(\w+):\s*\{([^}]*)\}", body)
    return {key: {k: float(v) for k, v in re.findall(r"(\w+):\s*([\d.]+)", fields)} for key, fields in rows}


def test_relation_presets_match_the_workshop_tables():
    body = _object_literal((FRONTEND / "lib" / "plan.ts").read_text(), "RELATION_PRESETS")
    expected = {
        name: {"min_days": t.min_days, "max_days": t.max_days, "share": t.share}
        for name, t in WORKSHOP_2016_TABLES.customer_relations.items()
    }
    assert _entries(body) == expected


def test_rotation_presets_match_the_workshop_tables():
    body = _object_literal((FRONTEND / "lib" / "plan.ts").read_text(), "ROTATION_PRESETS")
    expected = {
        name: {"min_days": low, "max_days": high} for name, (low, high) in WORKSHOP_2016_TABLES.inventory_days.items()
    }
    assert _entries(body) == expected


def test_results_page_labels_every_sensitivity_driver():
    example = json.loads((ROOT / "examples" / "questionnaire_lunch_shop_co.json").read_text(encoding="utf-8"))
    response = TestClient(app).post("/api/v1/canvas/plan", json=example, params={"iterations": 0})
    assert response.status_code == 200
    drivers = {row["driver"] for row in response.json()["sensitivity"]}
    source = (FRONTEND / "components" / "steps" / "ResultsStep.tsx").read_text()
    labels = re.search(r"const DRIVER_LABELS[^=]*=\s*\{(.*?)\n\};", source, re.S)
    assert labels, "DRIVER_LABELS not found"
    labelled = {key.strip('"') for key in re.findall(r'^\s*("[^"]+"|\w+):', labels.group(1), re.M)}
    assert drivers and drivers <= labelled
