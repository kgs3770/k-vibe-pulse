from tests.conftest import API_KEY, mention_payload


def test_ingest_requires_api_key(client, work):
    res = client.post("/api/mentions", json=mention_payload(work.id, "ext-1"))
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "unauthorized"


def test_ingest_creates_and_classifies(client, work):
    res = client.post("/api/mentions", json=mention_payload(work.id, "ext-1"), headers=API_KEY)
    assert res.status_code == 200
    assert res.json() == {"created_count": 1, "skipped_count": 0, "created_ids": [1]}
    feed = client.get(f"/api/works/{work.id}/feed").json()
    assert feed["mentions"][0]["sentiment"] == "positive"
    assert feed["mentions"][0]["characters"] == ["주인공"]


def test_ingest_idempotent_dedupe(client, work):
    payload = mention_payload(work.id, "ext-dup")
    first = client.post("/api/mentions", json=payload, headers=API_KEY).json()
    second = client.post("/api/mentions", json=payload, headers=API_KEY).json()
    assert first["created_count"] == 1
    assert second == {"created_count": 0, "skipped_count": 1, "created_ids": []}


def test_bulk_ingest_dedupes_within_batch(client, work):
    payload = {"mentions": [
        mention_payload(work.id, "b-1"),
        mention_payload(work.id, "b-1"),
        mention_payload(work.id, "b-2", text="Boring and terrible."),
    ]}
    res = client.post("/api/mentions/bulk", json=payload, headers=API_KEY)
    assert res.json()["created_count"] == 2
    assert res.json()["skipped_count"] == 1


def test_ingest_unknown_work_404(client):
    res = client.post("/api/mentions", json=mention_payload(9999, "ext-x"), headers=API_KEY)
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"


def test_ingest_validation_error_format(client, work):
    payload = mention_payload(work.id, "ext-bad", platform="tiktok")
    res = client.post("/api/mentions", json=payload, headers=API_KEY)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "validation_error"
