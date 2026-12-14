from tests.conftest import API_KEY, mention_payload

POS = "I love the lead, amazing!"
NEG = "Boring and terrible, the villain was annoying."
NEU = "Episode is out, the side character appears later."


def ingest(client, work, items):
    res = client.post("/api/mentions/bulk", json={"mentions": items}, headers=API_KEY)
    assert res.status_code == 200, res.text
    return res.json()


def test_summary_and_sentiment_math(client, work):
    ingest(client, work, [
        mention_payload(work.id, "s-1", text=POS),
        mention_payload(work.id, "s-2", text=POS),
        mention_payload(work.id, "s-3", text=NEG),
        mention_payload(work.id, "s-4", text=NEU),
    ])
    summary = client.get(f"/api/works/{work.id}/summary").json()
    assert summary["total_mentions"] == 4
    assert summary["positive_count"] == 2
    assert summary["negative_count"] == 1
    assert summary["neutral_count"] == 1
    # (2*100 + 1*50) / 4 = 62.5
    assert summary["positive_index"] == 62.5
    dist = client.get(f"/api/works/{work.id}/sentiment").json()
    assert dist["positive"] == {"count": 2, "ratio": 0.5}
    assert dist["negative"]["ratio"] == 0.25


def test_works_ranking_and_category_filter(client, work, db_session):
    from app.models import Work

    other = Work(category="웹툰", title="다른 작품", rating=4.9)
    db_session.add(other)
    db_session.commit()
    ingest(client, work, [mention_payload(work.id, "r-1"), mention_payload(work.id, "r-2")])
    ingest(client, other, [mention_payload(other.id, "r-3")])
    works = client.get("/api/works").json()["works"]
    assert [w["title"] for w in works] == ["테스트 작품", "다른 작품"]
    assert works[0]["rank"] == 1
    filtered = client.get("/api/works", params={"category": "웹툰"}).json()["works"]
    assert [w["title"] for w in filtered] == ["다른 작품"]


def test_trend_daily_positive_index(client, work):
    ingest(client, work, [
        mention_payload(work.id, "t-1", text=POS, posted_at="2026-06-01T10:00:00"),
        mention_payload(work.id, "t-2", text=NEG, posted_at="2026-06-01T11:00:00"),
        mention_payload(work.id, "t-3", text=POS, posted_at="2026-06-03T10:00:00"),
    ])
    trend = client.get(
        f"/api/works/{work.id}/sentiment/trend",
        params={"start_date": "2026-06-01", "end_date": "2026-06-03"},
    ).json()["trend"]
    assert [d["date"] for d in trend] == ["2026-06-01", "2026-06-02", "2026-06-03"]
    assert trend[0]["mention_count"] == 2
    assert trend[0]["positive_index"] == 50.0
    assert trend[1]["mention_count"] == 0
    assert trend[2]["positive_index"] == 100.0


def test_platform_breakdown(client, work):
    ingest(client, work, [
        mention_payload(work.id, "p-1", platform="x"),
        mention_payload(work.id, "p-2", platform="x"),
        mention_payload(work.id, "p-3", platform="x"),
        mention_payload(work.id, "p-4", platform="reddit"),
    ])
    platforms = {p["platform"]: p for p in client.get(f"/api/works/{work.id}/platforms").json()["platforms"]}
    assert platforms["x"]["count"] == 3
    assert platforms["x"]["ratio"] == 0.75
    assert platforms["reddit"]["ratio"] == 0.25


def test_country_wow_growth(client, work):
    # 기준 시점 = 최신 멘션(2026-06-04). 최근 7일 US 4건, 이전 7일 US 2건 -> +100%
    items = [
        mention_payload(work.id, f"c-cur-{i}", country="US", posted_at="2026-06-04T10:00:00")
        for i in range(4)
    ] + [
        mention_payload(work.id, f"c-prev-{i}", country="US", posted_at="2026-05-25T10:00:00")
        for i in range(2)
    ] + [
        mention_payload(work.id, "c-gb", country="GB", posted_at="2026-06-04T10:00:00")
    ]
    ingest(client, work, items)
    countries = {c["country"]: c for c in client.get(f"/api/works/{work.id}/countries").json()["countries"]}
    assert countries["US"]["buzz_count"] == 6
    assert countries["US"]["current_week_count"] == 4
    assert countries["US"]["previous_week_count"] == 2
    assert countries["US"]["wow_growth_percent"] == 100.0
    assert countries["GB"]["wow_growth_percent"] is None  # 이전 구간 0건


def test_character_quadrants(client, work):
    items = []
    # 주인공: 많이 언급 + 긍정
    items += [mention_payload(work.id, f"q-lead-{i}", text="I love the lead, amazing!") for i in range(6)]
    # 악역: 많이 언급 + 부정
    items += [mention_payload(work.id, f"q-vil-{i}", text="The villain is boring and annoying.") for i in range(5)]
    # 조연: 적게 언급 + 긍정
    items += [mention_payload(work.id, "q-side-0", text="The side character is lovely and fun.")]
    # 서브 주인공: 적게 언급 + 부정
    items += [mention_payload(work.id, "q-second-0", text="The second lead was dull and weak.")]
    ingest(client, work, items)
    chars = {c["name"]: c for c in client.get(f"/api/works/{work.id}/characters").json()["characters"]}
    assert chars["주인공"]["quadrant"] == "인기·호감"
    assert chars["악역"]["quadrant"] == "화제·논란"
    assert chars["조연"]["quadrant"] == "숨은 호감"
    assert chars["서브 주인공"]["quadrant"] == "관심 낮음"


def test_episode_spike_detection(client, work):
    items = []
    for ep in range(1, 11):
        items.append(mention_payload(work.id, f"e-{ep}-0", episode=ep))
    # 8화에 몰림
    items += [mention_payload(work.id, f"e-8-{i}", episode=8) for i in range(1, 20)]
    ingest(client, work, items)
    data = client.get(f"/api/works/{work.id}/episodes").json()
    spikes = [e["episode"] for e in data["episodes"] if e["is_spike"]]
    assert spikes == [8]
    ep8 = next(e for e in data["episodes"] if e["episode"] == 8)
    assert ep8["buzz_count"] == 20
    assert data["spike_threshold"] < 20


def test_feed_filters_and_pagination(client, work):
    ingest(client, work, [
        mention_payload(work.id, "f-1", text=POS, platform="x", country="US",
                        posted_at="2026-06-04T10:00:00"),
        mention_payload(work.id, "f-2", text=NEG, platform="reddit", country="GB",
                        posted_at="2026-06-04T11:00:00"),
        mention_payload(work.id, "f-3", text=POS, platform="reddit", country="US",
                        posted_at="2026-06-04T12:00:00"),
    ])
    feed = client.get(f"/api/works/{work.id}/feed").json()
    assert feed["total"] == 3
    assert feed["mentions"][0]["original_text"] == POS  # 최신순
    reddit = client.get(f"/api/works/{work.id}/feed", params={"platform": "reddit"}).json()
    assert reddit["total"] == 2
    negative = client.get(f"/api/works/{work.id}/feed", params={"sentiment": "negative"}).json()
    assert negative["total"] == 1
    us = client.get(f"/api/works/{work.id}/feed", params={"country": "us"}).json()
    assert us["total"] == 2
    page = client.get(f"/api/works/{work.id}/feed", params={"skip": 1, "limit": 1}).json()
    assert len(page["mentions"]) == 1
    assert page["mentions"][0]["platform"] == "reddit"


def test_unknown_work_analytics_404(client):
    assert client.get("/api/works/9999/summary").status_code == 404
