from tests.conftest import API_KEY


def test_seed_requires_api_key(client):
    assert client.post("/api/admin/seed").status_code == 401


def test_seed_creates_15_works_and_mentions(client):
    res = client.post("/api/admin/seed", headers=API_KEY)
    assert res.status_code == 200
    body = res.json()
    assert body["created_works"] == 15
    assert body["created_mentions"] == 600
    assert body["sample_data"] is True
    for category in ("영화·드라마", "웹툰", "웹소설"):
        works = client.get("/api/works", params={"category": category}).json()["works"]
        assert len(works) == 5
        assert all(w["mention_count"] == 40 for w in works)


def test_seed_idempotent(client):
    client.post("/api/admin/seed", headers=API_KEY)
    second = client.post("/api/admin/seed", headers=API_KEY).json()
    assert second["created_works"] == 0
    assert second["created_mentions"] == 0
    assert second["skipped_mentions"] == 600


def test_seed_analytics_nonempty(client):
    client.post("/api/admin/seed", headers=API_KEY)
    work_id = client.get("/api/works").json()["works"][0]["id"]
    summary = client.get(f"/api/works/{work_id}/summary").json()
    assert summary["total_mentions"] == 40
    assert 0 <= summary["positive_index"] <= 100
    countries = client.get(f"/api/works/{work_id}/countries").json()["countries"]
    assert len(countries) >= 3
    characters = client.get(f"/api/works/{work_id}/characters").json()["characters"]
    assert {c["name"] for c in characters} == {"주인공", "서브 주인공", "악역", "조연"}
    episodes = client.get(f"/api/works/{work_id}/episodes").json()["episodes"]
    assert episodes


def test_dashboard_served_with_sample_badge(client):
    for path in ("/", "/dashboard"):
        res = client.get(path)
        assert res.status_code == 200
        assert "K-Vibe Pulse" in res.text
        assert "샘플 데이터" in res.text
        assert "cdn" not in res.text.lower()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}
