"""저장된 멘션으로부터 분석 지표를 계산한다.

지표 정의
- 긍정 지수(positive index): (긍정*100 + 중립*50) / 전체, 0~100.
- 전주 대비 성장률: 기준 시점(해당 작품 최신 멘션 시각) 기준 최근 7일
  버즈량을 그 이전 7일과 비교한 변화율(%). 이전 구간이 0이면 null.
- 에피소드 스파이크: 회차별 버즈량이 평균 + 1.5*표준편차(모표준편차)를
  초과하면 스파이크로 표시한다.
- 캐릭터 사분면: 캐릭터별 멘션 수와 긍정률의 중앙값으로 나눈다.
"""

import statistics
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Character, Mention, Work


def positive_index(mentions: list[Mention]) -> float:
    if not mentions:
        return 0.0
    pos = sum(1 for m in mentions if m.sentiment == "positive")
    neu = sum(1 for m in mentions if m.sentiment == "neutral")
    return round((pos * 100 + neu * 50) / len(mentions), 1)


def work_mentions(db: Session, work_id: int) -> list[Mention]:
    return list(db.scalars(select(Mention).where(Mention.work_id == work_id)).all())


def summary(mentions: list[Mention]) -> dict:
    counts = Counter(m.sentiment for m in mentions)
    return {
        "total_mentions": len(mentions),
        "positive_index": positive_index(mentions),
        "positive_count": counts.get("positive", 0),
        "negative_count": counts.get("negative", 0),
        "neutral_count": counts.get("neutral", 0),
    }


def sentiment_distribution(mentions: list[Mention]) -> dict:
    counts = Counter(m.sentiment for m in mentions)
    total = len(mentions)
    return {
        key: {
            "count": counts.get(key, 0),
            "ratio": round(counts.get(key, 0) / total, 4) if total else 0.0,
        }
        for key in ("positive", "negative", "neutral")
    }


def sentiment_trend(
    mentions: list[Mention],
    start: date | None = None,
    end: date | None = None,
) -> list[dict]:
    by_day: dict[date, list[Mention]] = defaultdict(list)
    for m in mentions:
        by_day[m.posted_at.date()].append(m)
    if start and end:
        days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    else:
        days = sorted(by_day)
        if start:
            days = [d for d in days if d >= start]
        if end:
            days = [d for d in days if d <= end]
    return [
        {
            "date": day.isoformat(),
            "mention_count": len(by_day.get(day, [])),
            "positive_index": positive_index(by_day.get(day, [])),
            "positive_count": sum(1 for m in by_day.get(day, []) if m.sentiment == "positive"),
            "negative_count": sum(1 for m in by_day.get(day, []) if m.sentiment == "negative"),
        }
        for day in days
    ]


def platform_breakdown(mentions: list[Mention]) -> list[dict]:
    total = len(mentions)
    result = []
    for platform in ("x", "reddit"):
        subset = [m for m in mentions if m.platform == platform]
        result.append({
            "platform": platform,
            "count": len(subset),
            "ratio": round(len(subset) / total, 4) if total else 0.0,
            "positive_index": positive_index(subset),
        })
    return result


def country_buzz(mentions: list[Mention]) -> list[dict]:
    if not mentions:
        return []
    reference: datetime = max(m.posted_at for m in mentions)
    current_start = reference - timedelta(days=7)
    previous_start = reference - timedelta(days=14)
    total = len(mentions)
    countries = sorted({m.country for m in mentions})
    result = []
    for country in countries:
        subset = [m for m in mentions if m.country == country]
        current = sum(1 for m in subset if current_start < m.posted_at <= reference)
        previous = sum(1 for m in subset if previous_start < m.posted_at <= current_start)
        growth = round((current - previous) / previous * 100, 1) if previous else None
        result.append({
            "country": country,
            "buzz_count": len(subset),
            "share": round(len(subset) / total, 4),
            "current_week_count": current,
            "previous_week_count": previous,
            "wow_growth_percent": growth,
        })
    return sorted(result, key=lambda x: x["buzz_count"], reverse=True)


def character_matrix(db: Session, work: Work) -> list[dict]:
    characters = list(db.scalars(select(Character).where(Character.work_id == work.id)).all())
    stats = []
    for character in characters:
        tagged = [m for m in work.mentions if character in m.characters]
        pos = sum(1 for m in tagged if m.sentiment == "positive")
        stats.append({
            "character_id": character.id,
            "name": character.name,
            "mention_count": len(tagged),
            "positive_count": pos,
            "positive_rate": round(pos / len(tagged) * 100, 1) if tagged else 0.0,
        })
    if not stats:
        return stats
    median_count = statistics.median(s["mention_count"] for s in stats)
    median_rate = statistics.median(s["positive_rate"] for s in stats)
    for s in stats:
        high_count = s["mention_count"] >= median_count
        high_rate = s["positive_rate"] >= median_rate
        if high_count and high_rate:
            quadrant = "인기·호감"
        elif high_count:
            quadrant = "화제·논란"
        elif high_rate:
            quadrant = "숨은 호감"
        else:
            quadrant = "관심 낮음"
        s["quadrant"] = quadrant
    return sorted(stats, key=lambda x: x["mention_count"], reverse=True)


def episode_buzz(mentions: list[Mention]) -> dict:
    counts = Counter(m.episode for m in mentions if m.episode is not None)
    if not counts:
        return {"episodes": [], "mean": 0.0, "stddev": 0.0, "spike_threshold": 0.0}
    values = list(counts.values())
    mean = statistics.mean(values)
    stddev = statistics.pstdev(values)
    threshold = mean + 1.5 * stddev
    episodes = [
        {"episode": ep, "buzz_count": counts[ep], "is_spike": counts[ep] > threshold}
        for ep in sorted(counts)
    ]
    return {
        "episodes": episodes,
        "mean": round(mean, 2),
        "stddev": round(stddev, 2),
        "spike_threshold": round(threshold, 2),
    }
