"""규칙 기반 영문 감성 분류기.

AI 모델이 아니라 사전(lexicon) 기반이다. 부정어(not/never 등)가 감성 단어
앞 3토큰 안에 있으면 극성을 뒤집고, 강조 부사(very/really 등)는 가중치를
1.5배로 키운다. 점수 합이 +0.5 초과면 positive, -0.5 미만이면 negative,
그 사이는 neutral로 분류한다.
"""

import re

POSITIVE = {
    "amazing": 2.0, "awesome": 2.0, "beautiful": 1.5, "best": 2.0,
    "brilliant": 2.0, "captivating": 1.5, "enjoy": 1.0, "enjoyed": 1.0,
    "excellent": 2.0, "fantastic": 2.0, "favorite": 1.5, "favourite": 1.5,
    "fun": 1.0, "good": 1.0, "great": 1.5, "happy": 1.0, "heartwarming": 1.5,
    "hooked": 1.5, "incredible": 2.0, "interesting": 1.0, "love": 2.0,
    "loved": 2.0, "lovely": 1.5, "masterpiece": 2.5, "obsessed": 1.5,
    "perfect": 2.0, "recommend": 1.0, "satisfying": 1.5, "stunning": 2.0,
    "touching": 1.5, "underrated": 1.0, "wonderful": 2.0, "worth": 1.0,
}

NEGATIVE = {
    "annoying": 1.5, "awful": 2.0, "bad": 1.0, "boring": 1.5,
    "confusing": 1.0, "cringe": 1.5, "disappointed": 2.0, "disappointing": 2.0,
    "dragging": 1.0, "dull": 1.5, "frustrating": 1.5, "hate": 2.0,
    "hated": 2.0, "horrible": 2.0, "messy": 1.0, "overrated": 1.5,
    "predictable": 1.0, "slow": 0.5, "terrible": 2.0, "uninteresting": 1.5,
    "waste": 2.0, "weak": 1.0, "worst": 2.5,
}

NEGATIONS = {"not", "no", "never", "n't", "cannot", "can't", "don't", "doesn't",
             "didn't", "isn't", "wasn't", "aren't", "won't", "hardly", "barely"}
INTENSIFIERS = {"very", "really", "so", "absolutely", "totally", "extremely", "truly"}

_TOKEN_RE = re.compile(r"[a-z']+")


def classify_sentiment(text: str) -> tuple[str, float]:
    """(sentiment, score) 반환. score는 가중치 합(양수=긍정)."""
    tokens = _TOKEN_RE.findall(text.lower())
    score = 0.0
    for i, token in enumerate(tokens):
        weight = 0.0
        if token in POSITIVE:
            weight = POSITIVE[token]
        elif token in NEGATIVE:
            weight = -NEGATIVE[token]
        if weight == 0.0:
            continue
        window = tokens[max(0, i - 3):i]
        if any(t in INTENSIFIERS for t in window):
            weight *= 1.5
        if any(t in NEGATIONS for t in window):
            weight = -weight
        score += weight
    score = round(score, 3)
    if score > 0.5:
        return "positive", score
    if score < -0.5:
        return "negative", score
    return "neutral", score


def tag_characters(text: str, characters) -> list:
    """본문에서 캐릭터 키워드를 찾아 태깅한다.

    겹치는 매치는 더 긴 키워드를 우선한다(예: "second lead"가 매치되면
    그 안의 "lead"로 주인공까지 태깅하지 않는다).
    """
    lowered = text.lower()
    matches: list[tuple[int, int, object]] = []  # (start, end, character)
    for character in characters:
        keywords = [character.name] + [k.strip() for k in character.keywords.split(",") if k.strip()]
        for keyword in keywords:
            pattern = r"(?<!\w)" + re.escape(keyword.lower()) + r"(?!\w)"
            for m in re.finditer(pattern, lowered):
                matches.append((m.start(), m.end(), character))
    # 긴 매치 우선으로 겹침 제거
    matches.sort(key=lambda x: (x[1] - x[0]), reverse=True)
    kept: list[tuple[int, int, object]] = []
    for start, end, character in matches:
        if any(start < k_end and end > k_start for k_start, k_end, _ in kept):
            continue
        kept.append((start, end, character))
    result, seen = [], set()
    for _, _, character in sorted(kept):
        if character.id not in seen:
            seen.add(character.id)
            result.append(character)
    return result
