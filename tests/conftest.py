import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Character, Work

API_KEY = {"X-API-Key": "dev-ingest-key-change-me"}


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def work(db_session):
    w = Work(category="영화·드라마", title="테스트 작품", rating=4.5)
    db_session.add(w)
    db_session.flush()
    db_session.add_all([
        Character(work_id=w.id, name="주인공", keywords="the lead, main character"),
        Character(work_id=w.id, name="서브 주인공", keywords="the second lead, second lead"),
        Character(work_id=w.id, name="악역", keywords="the villain, villain"),
        Character(work_id=w.id, name="조연", keywords="the side character, side character"),
    ])
    db_session.commit()
    return w


def mention_payload(work_id, external_id, text="I love the lead, amazing episode!",
                   platform="x", country="US", episode=1,
                   posted_at="2026-06-04T10:00:00"):
    return {
        "work_id": work_id,
        "platform": platform,
        "country": country,
        "author_handle": "global_fan_1",
        "original_text": text,
        "translated_text": "번역문",
        "episode": episode,
        "posted_at": posted_at,
        "external_id": external_id,
    }
