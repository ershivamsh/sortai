"""The served client and collector review queue."""

from __future__ import annotations


def test_index_and_assets_are_served(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "SortAI" in page.text
    assert "js/main.js" in page.text
    assert "css/app.css" in page.text

    css = client.get("/css/app.css")
    assert css.status_code == 200
    assert "--crate-battery" in css.text

    js = client.get("/js/main.js")
    assert js.status_code == 200
    assert "boot()" in js.text


def test_collector_review_queue(client, collector_headers, recycler_headers):
    response = client.get("/api/collector/review", headers=collector_headers)
    assert response.status_code == 200
    rows = response.json()
    assert isinstance(rows, list)
    for row in rows:
        assert row["status"] == "review" or row["needs_review"] is True

    denied = client.get("/api/collector/review", headers=recycler_headers)
    assert denied.status_code == 403
