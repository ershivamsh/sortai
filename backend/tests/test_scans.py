"""Scan upload, safety routing, confirmation and role-gating tests."""

import io
import random
import uuid

from PIL import Image

from backend.tests.conftest import auth_header


def make_png(seed: str | None = None) -> bytes:
    rng = random.Random(seed or uuid.uuid4().hex)
    img = Image.new("RGB", (32, 32))
    img.putdata(
        [(rng.randrange(256), rng.randrange(256), rng.randrange(256)) for _ in range(32 * 32)]
    )
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def upload(client, headers, png: bytes, mode: str = "component"):
    return client.post(
        "/api/scans",
        files={"file": ("photo.png", png, "image/png")},
        data={"mode": mode},
        headers=headers,
    )


def test_upload_returns_labelled_mock_prediction(client, collector_headers):
    response = upload(client, collector_headers, make_png())
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["source"] == "mock"
    assert body["decision"] in {"propose", "needs_review", "hazard_warning"}
    assert body["predicted"] is not None
    assert "not a trained model" in body["disclaimer"]
    assert body["model_version"].startswith("mock")


def test_duplicate_upload_is_rejected(client, collector_headers):
    png = make_png("dupe-check")
    first = upload(client, collector_headers, png)
    assert first.status_code == 201
    second = upload(client, collector_headers, png)
    assert second.status_code == 409
    assert second.json()["detail"]["scan_id"] == first.json()["id"]


def test_invalid_image_is_rejected_not_faked(client, collector_headers):
    response = client.post(
        "/api/scans",
        files={"file": ("photo.png", b"this is not an image", "image/png")},
        data={"mode": "component"},
        headers=collector_headers,
    )
    assert response.status_code == 422
    assert "could not be read" in response.json()["detail"]


def test_whole_device_cannot_enter_a_crate(client, collector_headers):
    scan = upload(client, collector_headers, make_png(), mode="whole_device").json()
    confirm = client.post(
        f"/api/scans/{scan['id']}/confirm",
        json={"category_key": "cable"},
        headers=collector_headers,
    )
    assert confirm.status_code == 422
    assert "Whole devices" in confirm.json()["detail"]

    review = client.post(f"/api/scans/{scan['id']}/review", headers=collector_headers)
    assert review.status_code == 200
    assert review.json()["status"] == "review"


def test_confirm_adds_item_to_correct_crate(client, collector_headers):
    before = client.get("/api/collector/summary", headers=collector_headers).json()
    cable_before = next(c for c in before["crates"] if c["category"]["key"] == "cable")

    scan = upload(client, collector_headers, make_png()).json()
    confirm = client.post(
        f"/api/scans/{scan['id']}/confirm",
        json={"category_key": "cable", "weight_kg": 0.4, "weight_source": "manual"},
        headers=collector_headers,
    )
    assert confirm.status_code == 201, confirm.text
    payload = confirm.json()
    assert payload["item"]["weight_kg"] == 0.4
    assert payload["item"]["weight_source"] == "manual"
    assert payload["crate"]["category"]["color_name"] == "yellow"
    assert payload["scan"]["status"] in {"confirmed", "corrected"}

    after = client.get("/api/collector/summary", headers=collector_headers).json()
    cable_after = next(c for c in after["crates"] if c["category"]["key"] == "cable")
    assert cable_after["item_count"] == cable_before["item_count"] + 1
    assert round(cable_after["weight_kg"] - cable_before["weight_kg"], 3) == 0.4

    twice = client.post(
        f"/api/scans/{scan['id']}/confirm",
        json={"category_key": "cable"},
        headers=collector_headers,
    )
    assert twice.status_code == 409


def test_weight_requires_a_source(client, collector_headers):
    scan = upload(client, collector_headers, make_png()).json()
    response = client.post(
        f"/api/scans/{scan['id']}/confirm",
        json={"category_key": "cable", "weight_kg": 1.2},
        headers=collector_headers,
    )
    assert response.status_code == 422
    assert "source" in response.json()["detail"]


def test_unknown_category_goes_to_review_not_crate(client, collector_headers):
    scan = upload(client, collector_headers, make_png()).json()
    response = client.post(
        f"/api/scans/{scan['id']}/confirm",
        json={"category_key": "unknown"},
        headers=collector_headers,
    )
    assert response.status_code == 422


def test_battery_confirmation_requires_acknowledgement(client, collector_headers):
    scan = upload(client, collector_headers, make_png()).json()
    without_ack = client.post(
        f"/api/scans/{scan['id']}/confirm",
        json={"category_key": "battery", "weight_kg": 0.2, "weight_source": "manual"},
        headers=collector_headers,
    )
    assert without_ack.status_code == 422
    assert "hazardous" in without_ack.json()["detail"]

    with_ack = client.post(
        f"/api/scans/{scan['id']}/confirm",
        json={
            "category_key": "battery",
            "weight_kg": 0.2,
            "weight_source": "manual",
            "acknowledge_hazard": True,
        },
        headers=collector_headers,
    )
    assert with_ack.status_code == 201, with_ack.text
    assert with_ack.json()["crate"]["category"]["color_name"] == "red"


def test_hazard_alerts_are_recorded_and_acknowledged(client, collector_headers):
    from backend.database import SessionLocal
    from backend.models import HazardAlert, Scan, User

    db = SessionLocal()
    try:
        collector = db.query(User).filter(User.username == "collector_demo").one()
        scan = Scan(
            collector_user_id=collector.id,
            mode="component",
            status="pending_review",
            source="mock",
            predicted_category_key="battery",
            predicted_label="Batteries (hazardous)",
            confidence=0.93,
            decision="hazard_warning",
            hazard_flags=["battery_suspected"],
            warnings=["battery_hazard_generic"],
            needs_review=False,
        )
        db.add(scan)
        db.flush()
        db.add(
            HazardAlert(
                scan_id=scan.id,
                user_id=collector.id,
                alert_key="battery_hazard_generic",
                severity="high",
            )
        )
        db.commit()
        scan_id = scan.id
    finally:
        db.close()

    confirm = client.post(
        f"/api/scans/{scan_id}/confirm",
        json={
            "category_key": "battery",
            "weight_kg": 0.3,
            "weight_source": "manual",
            "acknowledge_hazard": True,
        },
        headers=collector_headers,
    )
    assert confirm.status_code == 201, confirm.text
    alerts = confirm.json()["scan"]["alerts"]
    assert len(alerts) == 1
    assert alerts[0]["acknowledged"] is True


def test_other_collectors_cannot_read_or_confirm(client, collector_headers):
    scan = upload(client, collector_headers, make_png()).json()

    username = f"collector_{uuid.uuid4().hex[:8]}"
    register = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "password": "s3cure-pass",
            "display_name": "Second Collector",
            "role": "collector",
        },
    )
    assert register.status_code == 201
    other = auth_header(client, username, "s3cure-pass")

    assert client.get(f"/api/scans/{scan['id']}", headers=other).status_code == 403
    denied = client.post(
        f"/api/scans/{scan['id']}/confirm",
        json={"category_key": "cable"},
        headers=other,
    )
    assert denied.status_code == 403


def test_recycler_cannot_scan(client, recycler_headers):
    response = upload(client, recycler_headers, make_png())
    assert response.status_code == 403


def test_recycler_summary(client, recycler_headers):
    response = client.get("/api/recycler/summary", headers=recycler_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["recycler"]["verification_status"] == "verified"
    assert body["recycler"]["is_demo"] is True
    assert len(body["categories_handled"]) == 4
    assert "Fictional demo" in body["note"]


def test_admin_summary_and_review_queue(client, admin_headers, collector_headers):
    summary = client.get("/api/admin/summary", headers=admin_headers)
    assert summary.status_code == 200
    body = summary.json()
    assert body["users_total"] >= 5
    assert body["review_queue"] >= 1
    assert "simulated" in body["note"]

    queue = client.get("/api/admin/review-queue", headers=admin_headers)
    assert queue.status_code == 200
    assert isinstance(queue.json(), list)

    denied = client.get("/api/admin/summary", headers=collector_headers)
    assert denied.status_code == 403


def test_language_update(client, collector_headers):
    response = client.patch("/api/auth/me", json={"language": "hi"}, headers=collector_headers)
    assert response.status_code == 200
    assert response.json()["language"] == "hi"
    reset = client.patch("/api/auth/me", json={"language": "en"}, headers=collector_headers)
    assert reset.status_code == 200


def test_collector_summary_shape(client, collector_headers):
    response = client.get("/api/collector/summary", headers=collector_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["collector"]["is_demo"] is True
    assert set(body["stats"]) >= {
        "scans_today",
        "items_in_crates",
        "needs_review",
        "open_hazard_alerts",
        "completed_pickups",
        "earnings",
    }
    assert len(body["crates"]) == 7
    keys = [c["category"]["key"] for c in body["crates"]]
    assert keys[-1] == "unknown"
