from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import analytics
from app.database import get_db
from app.models import Mention, Work

router = APIRouter(tags=["analytics"])


def get_work_or_404(db: Session, work_id: int) -> Work:
    work = db.get(Work, work_id)
    if work is None:
        raise HTTPException(status_code=404, detail=f"작품 id={work_id}를 찾을 수 없습니다.")
    return work


def work_payload(work: Work, mentions: list[Mention]) -> dict:
    return {
        "id": work.id,
        "category": work.category,
        "title": work.title,
        "rating": work.rating,
        "mention_count": len(mentions),
        "positive_index": analytics.positive_index(mentions),
    }


@router.get("/api/works")
def list_works(category: str | None = None, db: Session = Depends(get_db)):
    query = select(Work)
    if category:
        query = query.where(Work.category == category)
    works = list(db.scalars(query).all())
    ranked = [work_payload(w, analytics.work_mentions(db, w.id)) for w in works]
    ranked.sort(key=lambda x: (x["mention_count"], x["rating"]), reverse=True)
    for rank, item in enumerate(ranked, start=1):
        item["rank"] = rank
    return {"works": ranked}


@router.get("/api/works/{work_id}/summary")
def work_summary(work_id: int, db: Session = Depends(get_db)):
    work = get_work_or_404(db, work_id)
    mentions = analytics.work_mentions(db, work_id)
    return {**work_payload(work, mentions), **analytics.summary(mentions)}


@router.get("/api/works/{work_id}/sentiment")
def work_sentiment(work_id: int, db: Session = Depends(get_db)):
    get_work_or_404(db, work_id)
    return analytics.sentiment_distribution(analytics.work_mentions(db, work_id))


@router.get("/api/works/{work_id}/sentiment/trend")
def work_sentiment_trend(
    work_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
):
    get_work_or_404(db, work_id)
    if start_date and end_date and end_date < start_date:
        raise HTTPException(status_code=422, detail="end_date는 start_date보다 빠를 수 없습니다.")
    trend = analytics.sentiment_trend(analytics.work_mentions(db, work_id), start_date, end_date)
    return {"trend": trend}


@router.get("/api/works/{work_id}/platforms")
def work_platforms(work_id: int, db: Session = Depends(get_db)):
    get_work_or_404(db, work_id)
    return {"platforms": analytics.platform_breakdown(analytics.work_mentions(db, work_id))}


@router.get("/api/works/{work_id}/countries")
def work_countries(work_id: int, db: Session = Depends(get_db)):
    get_work_or_404(db, work_id)
    return {"countries": analytics.country_buzz(analytics.work_mentions(db, work_id))}


@router.get("/api/works/{work_id}/characters")
def work_characters(work_id: int, db: Session = Depends(get_db)):
    work = get_work_or_404(db, work_id)
    return {"characters": analytics.character_matrix(db, work)}


@router.get("/api/works/{work_id}/episodes")
def work_episodes(work_id: int, db: Session = Depends(get_db)):
    get_work_or_404(db, work_id)
    return analytics.episode_buzz(analytics.work_mentions(db, work_id))


@router.get("/api/works/{work_id}/feed")
def work_feed(
    work_id: int,
    platform: str | None = None,
    sentiment: str | None = None,
    country: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    get_work_or_404(db, work_id)
    query = select(Mention).where(Mention.work_id == work_id)
    if platform:
        query = query.where(Mention.platform == platform)
    if sentiment:
        query = query.where(Mention.sentiment == sentiment)
    if country:
        query = query.where(Mention.country == country.upper())
    total = len(list(db.scalars(query).all()))
    mentions = list(
        db.scalars(query.order_by(Mention.posted_at.desc(), Mention.id.desc()).offset(skip).limit(limit)).all()
    )
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "mentions": [
            {
                "id": m.id,
                "platform": m.platform,
                "country": m.country,
                "author_handle": m.author_handle,
                "original_text": m.original_text,
                "translated_text": m.translated_text,
                "episode": m.episode,
                "posted_at": m.posted_at.isoformat(),
                "sentiment": m.sentiment,
                "sentiment_score": m.sentiment_score,
                "characters": [c.name for c in m.characters],
            }
            for m in mentions
        ],
    }
