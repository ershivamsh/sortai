"""Health, taxonomy catalogue and schema-integrity tests."""

from sqlalchemy import inspect

from backend.database import engine

EXPECTED_TABLES = {
    "users",
    "collector_profiles",
    "recycler_profiles",
    "material_categories",
    "crates",
    "scans",
    "classification_results",
    "hazard_alerts",
    "crate_items",
    "inventory_transactions",
    "material_lots",
    "pickup_requests",
    "bids",
    "pickups",
    "purity_inspections",
    "payment_records",
    "user_corrections",
    "audit_events",
}


def test_health_ok(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["prediction_provider"] == "mock"
    assert "no trained model" in body["inference_note"]


def test_category_catalogue_seeded(client):
    response = client.get("/api/meta/categories")
    assert response.status_code == 200
    categories = {c["key"]: c for c in response.json()}
    assert set(categories) == {
        "pcb", "battery", "copper_motor", "cable", "display", "glass_plastic", "unknown",
    }
    battery = categories["battery"]
    assert battery["crate_number"] == 2
    assert battery["color_name"] == "red"
    assert battery["hazard_level"] == "hazard"
    assert categories["unknown"]["review_required"] is True
    assert categories["unknown"]["crate_number"] is None
    pcb = categories["pcb"]
    assert pcb["color_name"] == "green" and pcb["crate_number"] == 1
    assert pcb["threshold_kg"] == 2.0


def test_all_domain_tables_created():
    names = set(inspect(engine).get_table_names())
    missing = EXPECTED_TABLES - names
    assert not missing, f"missing tables: {missing}"
