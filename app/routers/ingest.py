from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Character, Mention, Work
from app.schemas import BulkMentionIn, IngestResult, MentionIn
from app.sentiment import classify_sentiment, tag_characters

router = APIRouter(tags=["ingestion"])


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if x_api_key != settings.ingest_api_key:
        raise HTTPException(status_code=401, detail="유효한 X-API-Key 헤더가 필요합니다.")


def ingest_mentions(db: Session, items: list[MentionIn]) -> IngestResult:
    """external_id 기준 멱등 수집. 이미 있는 멘션은 건너뛴다."""
    existing = set(db.scalars(select(Mention.external_id)).all())
    works: dict[int, Work] = {}
    characters_by_work: dict[int, list[Character]] = {}
    created_ids: list[int] = []
    skipped = 0
    for item in items:
        if item.external_id in existing:
            skipped += 1
            continue
        if item.work_id not in works:
            work = db.get(Work, item.work_id)
            if work is None:
                raise HTTPException(status_code=404, detail=f"작품 id={item.work_id}를 찾을 수 없습니다.")
            works[item.work_id] = work
            characters_by_work[item.work_id] = list(
                db.scalars(select(Character).where(Character.work_id == item.work_id)).all()
            )
        sentiment, score = classify_sentiment(item.original_text)
        mention = Mention(
            work_id=item.work_id,
            platform=item.platform,
            country=item.country.upper(),
            author_handle=item.author_handle,
            original_text=item.original_text,
            translated_text=item.translated_text,
            episode=item.episode,
            posted_at=item.posted_at.replace(tzinfo=None),
            external_id=item.external_id,
            sentiment=sentiment,
            sentiment_score=score,
        )
        mention.characters = tag_characters(item.original_text, characters_by_work[item.work_id])
        db.add(mention)
        db.flush()
        existing.add(item.external_id)
        created_ids.append(mention.id)
    db.commit()
    return IngestResult(created_count=len(created_ids), skipped_count=skipped, created_ids=created_ids)


@router.post("/api/mentions", response_model=IngestResult, dependencies=[Depends(require_api_key)])
def create_mention(item: MentionIn, db: Session = Depends(get_db)):
    return ingest_mentions(db, [item])


@router.post("/api/mentions/bulk", response_model=IngestResult, dependencies=[Depends(require_api_key)])
def create_mentions_bulk(payload: BulkMentionIn, db: Session = Depends(get_db)):
    return ingest_mentions(db, payload.mentions)
