"""Marketplace: threshold publishing, bid eligibility, pickup verification, demo payments."""

from __future__ import annotations

import io
import random
import uuid

from PIL import Image

from backend.tests.conftest import auth_header

PASSWORD = "marketpass1"


def make_png() -> bytes:
    rng = random.Random(uuid.uuid4().hex)
    img = Image.new("RGB", (32, 32))
    img.putdata(
        [(rng.randrange(256), rng.randrange(256), rng.randrange(256)) for _ in range(32 * 32)]
    )
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def new_collector_headers(client) -> dict:
    username = f"market_{uuid.uuid4().hex[:8]}"
    created = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "password": PASSWORD,
            "display_name": "Market Test Collector",
            "role": "collector",
            "language": "en",
        },
    )
    assert created.status_code == 201, created.text
    return auth_header(client, username, PASSWORD)


def add_item(client, headers, category_key: str, weight: float) -> dict:
    upload = client.post(
        "/api/scans",
        files={"file": ("photo.png", make_png(), "image/png")},
        data={"mode": "component"},
        headers=headers,
    )
    assert upload.status_code == 201, upload.text
    scan = upload.json()
    confirm = client.post(
        f"/api/scans/{scan['id']}/confirm",
        json={
            "category_key": category_key,
            "weight_kg": weight,
            "weight_source": "manual",
            "acknowledge_hazard": category_key == "battery",
        },
        headers=headers,
    )
    assert confirm.status_code == 201, confirm.text
    return confirm.json()


def test_marketplace_end_to_end(client, recycler_headers, admin_headers):
    collector = new_collector_headers(client)
    pending = auth_header(client, "recycler_pending_demo")

    # Below threshold: publishing is refused with a useful explanation.
    add_item(client, collector, "cable", 1.0)
    early = client.post(
        "/api/collector/lots", json={"category_key": "cable"}, headers=collector
    )
    assert early.status_code == 409
    assert early.json()["detail"]["threshold_kg"] == 3.0

    # Reach the cable threshold (1.0 + 2.1 = 3.1 kg).
    add_item(client, collector, "cable", 2.1)
    published = client.post(
        "/api/collector/lots",
        json={"category_key": "cable", "note": "Dry, sorted cables."},
        headers=collector,
    )
    assert published.status_code == 201, published.text
    lot = published.json()
    assert lot["status"] == "open"
    assert lot["category"]["key"] == "cable"
    assert lot["estimated_weight_kg"] == 3.1
    assert lot["code"].startswith("LOT-")

    # Items are reserved, so the crate is no longer available inventory.
    crates = client.get("/api/collector/crates", headers=collector).json()
    cable = next(row for row in crates if row["category"]["key"] == "cable")
    assert cable["item_count"] == 0
    assert cable["total_items"] == 2

    # A crate cannot be published twice while a lot is open.
    again = client.post(
        "/api/collector/lots", json={"category_key": "cable"}, headers=collector
    )
    assert again.status_code == 409

    # Unverified recyclers cannot bid.
    locked = client.post(
        f"/api/recycler/lots/{lot['id']}/bids",
        json={"price_per_unit": 100},
        headers=pending,
    )
    assert locked.status_code == 403
    assert "verification" in locked.json()["detail"].lower()

    # Verified recycler bids on a category it handles.
    bid_response = client.post(
        f"/api/recycler/lots/{lot['id']}/bids",
        json={"price_per_unit": 120, "conditions": "Sorted cables only."},
        headers=recycler_headers,
    )
    assert bid_response.status_code == 201, bid_response.text
    bid = bid_response.json()
    assert bid["estimated_total"] == 372.0  # 120 * 3.1 kg
    assert bid["status"] == "active"

    # Editing a bid replaces the active amount instead of stacking bids.
    edited = client.post(
        f"/api/recycler/lots/{lot['id']}/bids",
        json={"price_per_unit": 130},
        headers=recycler_headers,
    )
    assert edited.status_code == 201
    assert edited.json()["id"] == bid["id"]
    assert edited.json()["price_per_unit"] == 130

    # A different category is outside this recycler's handled list.
    add_item(client, collector, "battery", 1.2)
    battery_lot = client.post(
        "/api/collector/lots", json={"category_key": "battery"}, headers=collector
    )
    assert battery_lot.status_code == 201, battery_lot.text
    wrong_category = client.post(
        f"/api/recycler/lots/{battery_lot.json()['id']}/bids",
        json={"price_per_unit": 50},
        headers=recycler_headers,
    )
    assert wrong_category.status_code == 403

    # Collector accepts exactly one bid; a pickup is scheduled.
    accepted = client.post(
        f"/api/collector/lots/{lot['id']}/bids/{bid['id']}/accept",
        headers=collector,
    )
    assert accepted.status_code == 200, accepted.text
    pickup = accepted.json()
    assert pickup["status"] == "scheduled"
    assert pickup["bid"]["status"] == "accepted"
    assert pickup["agreed_amount"] == 403.0  # 130 * 3.1

    # The recycler cannot inspect before the handover weight exists.
    too_early = client.post(
        f"/api/recycler/pickups/{pickup['id']}/verify",
        json={"category_matches": True, "purity_percent": 90},
        headers=recycler_headers,
    )
    assert too_early.status_code == 409

    # Collector records the actual handover weight.
    collected = client.post(
        f"/api/collector/pickups/{pickup['id']}/collected",
        json={"actual_weight_kg": 3.0, "note": "Weighed at handover."},
        headers=collector,
    )
    assert collected.status_code == 200, collected.text
    assert collected.json()["status"] == "collected"
    assert collected.json()["actual_weight_kg"] == 3.0
    assert collected.json()["agreed_amount"] == 390.0  # 130 * 3.0

    # Payment is blocked until quality is inspected.
    early_pay = client.post(
        f"/api/recycler/pickups/{pickup['id']}/pay", headers=recycler_headers
    )
    assert early_pay.status_code == 409

    verified = client.post(
        f"/api/recycler/pickups/{pickup['id']}/verify",
        json={
            "category_matches": True,
            "purity_percent": 92,
            "contamination_notes": "Small amount of insulation.",
            "adjustment_factor": 0.9,
        },
        headers=recycler_headers,
    )
    assert verified.status_code == 200, verified.text
    assert verified.json()["status"] == "quality_verified"
    assert verified.json()["inspection"]["adjusted_amount"] == 351.0  # 390 * 0.9

    payments_before = client.get("/api/admin/summary", headers=admin_headers).json()

    payment = client.post(
        f"/api/recycler/pickups/{pickup['id']}/pay", headers=recycler_headers
    )
    assert payment.status_code == 200, payment.text
    body = payment.json()
    assert body["agreed_amount"] == 390.0
    assert body["final_amount"] == 351.0
    assert body["is_demo"] is True
    assert body["method"] == "demo_transfer"
    assert "No Money Transferred" in body["label"]
    assert body["reference"].startswith("DEMO-")

    # The pickup is completed and the lot is sold.
    market = client.get("/api/collector/market", headers=collector).json()
    sold = next(item for item in market["lots"] if item["id"] == lot["id"])
    assert sold["status"] == "sold"
    assert sold["payment"]["final_amount"] == 351.0
    assert sold["pickup"]["status"] == "completed"

    recycler_market = client.get("/api/recycler/market", headers=recycler_headers).json()
    completed = next(
        item for item in recycler_market["pickups"] if item["id"] == pickup["id"]
    )
    assert completed["status"] == "completed"
    assert completed["payment"]["is_demo"] is True

    payments_after = client.get("/api/admin/summary", headers=admin_headers).json()
    assert payments_after["demo_payments_count"] == payments_before["demo_payments_count"] + 1
    assert (
        round(payments_after["demo_payments_total"] - payments_before["demo_payments_total"], 2)
        == 351.0
    )


def test_marketplace_roles_are_enforced(client, collector_headers, recycler_headers):
    # Recyclers cannot publish; collectors cannot bid, verify or pay.
    publish = client.post(
        "/api/collector/lots", json={"category_key": "cable"}, headers=recycler_headers
    )
    assert publish.status_code == 403

    bid = client.post(
        "/api/recycler/lots/1/bids", json={"price_per_unit": 10}, headers=collector_headers
    )
    assert bid.status_code == 403

    verify = client.post(
        "/api/recycler/pickups/1/verify",
        json={"category_matches": True, "purity_percent": 90},
        headers=collector_headers,
    )
    assert verify.status_code == 403

    pay = client.post("/api/recycler/pickups/1/pay", headers=collector_headers)
    assert pay.status_code == 403

    market = client.get("/api/recycler/market", headers=collector_headers)
    assert market.status_code == 403


def test_cancel_lot_releases_items(client, recycler_headers):
    collector = new_collector_headers(client)
    # Registering is idempotent in this helper; add a fresh battery lot.
    add_item(client, collector, "battery", 1.1)
    published = client.post(
        "/api/collector/lots", json={"category_key": "battery"}, headers=collector
    )
    assert published.status_code == 201, published.text
    lot = published.json()

    # A bid cannot be placed by a recycler that does not handle batteries.
    blocked = client.post(
        f"/api/recycler/lots/{lot['id']}/bids",
        json={"price_per_unit": 20},
        headers=recycler_headers,
    )
    assert blocked.status_code == 403

    cancelled = client.post(
        f"/api/collector/lots/{lot['id']}/cancel", headers=collector
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    crates = client.get("/api/collector/crates", headers=collector).json()
    battery = next(row for row in crates if row["category"]["key"] == "battery")
    assert battery["item_count"] >= 1
    assert battery["threshold_reached"] is True
