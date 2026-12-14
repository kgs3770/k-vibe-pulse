"""결정적(deterministic) 샘플 데이터 시더.

원본 과제 제출작의 작품 15개와 샘플 멘션 수백 건을 만든다. 고정 RNG
시드를 쓰므로 실행할 때마다 같은 데이터가 생성되고, external_id 기준
멱등이라 다시 실행해도 중복이 생기지 않는다. 실제 수집 데이터가 아니다.
"""

import random
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Character, Mention, Work
from app.sentiment import classify_sentiment, tag_characters

WORKS: list[tuple[str, str, float]] = [
    ("영화·드라마", "모두가 자신의 무가치함과 싸우고 있다", 4.5),
    ("영화·드라마", "허수아비", 4.2),
    ("영화·드라마", "원더풀스", 4.4),
    ("영화·드라마", "골드랜드", 4.1),
    ("영화·드라마", "기리고", 4.3),
    ("웹툰", "황제와 비밀 연애 중인데 나는 그걸 몰라", 4.7),
    ("웹툰", "북부 대공", 4.3),
    ("웹툰", "군림천하", 4.6),
    ("웹툰", "이번 생은 가주가 되겠습니다", 4.5),
    ("웹툰", "백작가의 망나니가 되었다", 4.4),
    ("웹소설", "봄을 담다", 4.5),
    ("웹소설", "깨어난 야수", 4.4),
    ("웹소설", "살린 대가", 4.2),
    ("웹소설", "태오의 이유", 4.6),
    ("웹소설", "계약이 끝난 후에", 4.3),
]

# 실제 출연진 이름 대신 역할 라벨 + 영문 키워드
CHARACTERS: list[tuple[str, str]] = [
    ("주인공", "the lead, main character, protagonist"),
    ("서브 주인공", "the second lead, second lead"),
    ("악역", "the villain, villain, antagonist"),
    ("조연", "the side character, side character, supporting character"),
]

# (영문 원문 템플릿, 한국어 번역 템플릿) — {char}는 영문 캐릭터 표현, {char_ko}는 역할 라벨
POSITIVE_TEMPLATES = [
    ("Episode {ep} was amazing, {char} completely stole the show. I love this series!",
     "{ep}화 정말 대단했어요. {char_ko}이(가) 완전히 장면을 장악했어요. 이 작품 너무 좋아요!"),
    ("The chemistry around {char} is beautiful and heartwarming. Best episode so far.",
     "{char_ko}을(를) 둘러싼 케미가 아름답고 따뜻해요. 지금까지 최고의 회차예요."),
    ("I am totally hooked. {char} is my favorite and the writing is brilliant.",
     "완전히 빠져들었어요. {char_ko}이(가) 최애고 각본이 훌륭해요."),
    ("Such a satisfying episode. {char} deserves all the praise, highly recommend.",
     "정말 만족스러운 회차였어요. {char_ko}은(는) 칭찬받을 자격이 있어요. 강력 추천합니다."),
]
NEGATIVE_TEMPLATES = [
    ("Episode {ep} felt boring and predictable. {char} was honestly annoying this time.",
     "{ep}화는 지루하고 뻔했어요. 이번엔 {char_ko}이(가) 솔직히 짜증났어요."),
    ("I was disappointed. The plot around {char} is messy and frustrating.",
     "실망했어요. {char_ko} 관련 전개가 산만하고 답답해요."),
    ("This episode was a waste of time, {char} had weak and dull scenes.",
     "이번 회차는 시간 낭비였어요. {char_ko} 장면이 약하고 밋밋했어요."),
]
NEUTRAL_TEMPLATES = [
    ("Episode {ep} is out now. {char} appears in the second half, waiting for subtitles.",
     "{ep}화가 공개됐어요. {char_ko}은(는) 후반부에 등장하고, 자막을 기다리는 중이에요."),
    ("Watching episode {ep} tonight. Curious how {char} will react to the reveal.",
     "오늘 밤 {ep}화를 볼 예정이에요. {char_ko}이(가) 반전에 어떻게 반응할지 궁금해요."),
    ("New episode discussion thread. {char} got a lot of screen time this week.",
     "새 회차 토론 스레드예요. 이번 주 {char_ko} 분량이 많았어요."),
]

CHAR_PHRASES = {
    "주인공": "the lead",
    "서브 주인공": "the second lead",
    "악역": "the villain",
    "조연": "the side character",
}

COUNTRIES = ["US", "GB", "CA", "AU", "PH", "ID", "BR", "MX", "DE", "FR"]
COUNTRY_WEIGHTS = [30, 12, 8, 6, 12, 10, 8, 6, 4, 4]
BASE_TIME = datetime(2026, 6, 4, 12, 0, 0)  # 원본 제출 시점 기준 고정
MENTIONS_PER_WORK = 40


def seed(db: Session) -> dict:
    rng = random.Random(42)
    created_works = 0
    created_mentions = 0
    skipped_mentions = 0
    existing_external_ids = set(db.scalars(select(Mention.external_id)).all())

    for work_index, (category, title, rating) in enumerate(WORKS):
        work = db.scalar(select(Work).where(Work.category == category, Work.title == title))
        if work is None:
            work = Work(category=category, title=title, rating=rating)
            db.add(work)
            db.flush()
            created_works += 1
        characters: list[Character] = []
        for name, keywords in CHARACTERS:
            character = db.scalar(
                select(Character).where(Character.work_id == work.id, Character.name == name)
            )
            if character is None:
                character = Character(work_id=work.id, name=name, keywords=keywords)
                db.add(character)
                db.flush()
            characters.append(character)

        for i in range(MENTIONS_PER_WORK):
            external_id = f"seed-{work_index}-{i}"
            # RNG 소비 순서를 고정해 멱등 재실행 시에도 같은 데이터가 되게 한다.
            roll = rng.random()
            if roll < 0.55:
                template = rng.choice(POSITIVE_TEMPLATES)
            elif roll < 0.8:
                template = rng.choice(NEGATIVE_TEMPLATES)
            else:
                template = rng.choice(NEUTRAL_TEMPLATES)
            character = rng.choice(characters)
            episode = rng.randint(1, 12)
            # 특정 회차에 버즈가 몰리도록 가중: 8화 근처 선호
            if rng.random() < 0.25:
                episode = 8
            platform = "x" if rng.random() < 0.6 else "reddit"
            country = rng.choices(COUNTRIES, weights=COUNTRY_WEIGHTS)[0]
            posted_at = BASE_TIME - timedelta(
                days=rng.randint(0, 27), hours=rng.randint(0, 23), minutes=rng.randint(0, 59)
            )
            author = f"global_fan_{rng.randint(100, 999)}"
            if external_id in existing_external_ids:
                skipped_mentions += 1
                continue
            original = template[0].format(ep=episode, char=CHAR_PHRASES[character.name])
            translated = template[1].format(ep=episode, char_ko=character.name)
            sentiment, score = classify_sentiment(original)
            mention = Mention(
                work_id=work.id,
                platform=platform,
                country=country,
                author_handle=author,
                original_text=original,
                translated_text=translated,
                episode=episode,
                posted_at=posted_at,
                external_id=external_id,
                sentiment=sentiment,
                sentiment_score=score,
            )
            mention.characters = tag_characters(original, characters)
            db.add(mention)
            existing_external_ids.add(external_id)
            created_mentions += 1
    db.commit()
    return {
        "created_works": created_works,
        "created_mentions": created_mentions,
        "skipped_mentions": skipped_mentions,
        "sample_data": True,
    }


if __name__ == "__main__":
    from app.database import Base, SessionLocal, engine

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        print(seed(session))
