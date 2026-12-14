from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class Work(Base):
    __tablename__ = "works"
    __table_args__ = (UniqueConstraint("category", "title", name="uq_work_category_title"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(50), index=True)
    title: Mapped[str] = mapped_column(String(300))
    rating: Mapped[float] = mapped_column(Float)

    characters: Mapped[list["Character"]] = relationship(back_populates="work", cascade="all, delete-orphan")
    mentions: Mapped[list["Mention"]] = relationship(back_populates="work", cascade="all, delete-orphan")


class Character(Base):
    __tablename__ = "characters"
    __table_args__ = (UniqueConstraint("work_id", "name", name="uq_character_work_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    work_id: Mapped[int] = mapped_column(ForeignKey("works.id"), index=True)
    # 실제 출연진 이름이 아닌 역할 라벨(주인공/악역 등)을 쓴다.
    name: Mapped[str] = mapped_column(String(100))
    # 멘션 본문에서 이 캐릭터를 찾기 위한 키워드(쉼표 구분, 영문 포함)
    keywords: Mapped[str] = mapped_column(String(500), default="")

    work: Mapped[Work] = relationship(back_populates="characters")


class MentionCharacter(Base):
    __tablename__ = "mention_characters"

    mention_id: Mapped[int] = mapped_column(ForeignKey("mentions.id"), primary_key=True)
    character_id: Mapped[int] = mapped_column(ForeignKey("characters.id"), primary_key=True)


class Mention(Base):
    __tablename__ = "mentions"

    id: Mapped[int] = mapped_column(primary_key=True)
    work_id: Mapped[int] = mapped_column(ForeignKey("works.id"), index=True)
    platform: Mapped[str] = mapped_column(String(20), index=True)  # x | reddit
    country: Mapped[str] = mapped_column(String(10), index=True)  # ISO 국가 코드
    author_handle: Mapped[str] = mapped_column(String(100))
    original_text: Mapped[str] = mapped_column(Text)
    # 번역은 수집 시점에 제공받는 필드다. 자동 번역(AI)을 수행하지 않는다.
    translated_text: Mapped[str] = mapped_column(Text)
    episode: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    posted_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    external_id: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    sentiment: Mapped[str] = mapped_column(String(20), index=True)  # positive | negative | neutral
    sentiment_score: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    work: Mapped[Work] = relationship(back_populates="mentions")
    characters: Mapped[list[Character]] = relationship(secondary="mention_characters")
