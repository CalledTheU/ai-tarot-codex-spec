# Author: WangLei
# Email: WangLei1578@outlook.com
# Date: 2026-11-03

from app.schemas import Interpretation


def validate(text, cards, sources=None):
    if len(text) > 64000:
        raise ValueError("MODEL_RESPONSE_TOO_LARGE")
    output = Interpretation.model_validate_json(text)
    allowed = {s["source_id"]: s for s in sources} if sources is not None else None
    expected = {c["position_index"]: c for c in cards}
    seen = set()
    for item in output.card_interpretations:
        original = expected.get(item.position_index)
        if original is None or item.position_index in seen:
            raise ValueError("CARD_MISMATCH")
        seen.add(item.position_index)
        for key in ("card_id", "position_name", "orientation"):
            if str(getattr(item, key)) != original[key]:
                raise ValueError("CARD_MISMATCH")
        if item.source_ids != [original["source_id"]]:
            raise ValueError("SOURCE_MISMATCH")
        if allowed is not None:
            source = allowed.get(original["source_id"])
            if (
                source is None
                or any(source[k] != original[k] for k in ("card_id", "orientation"))
                or source["excerpt"] != original["traditional_meaning"]
            ):
                raise ValueError("SOURCE_MISMATCH")
        if item.traditional_meaning != original["traditional_meaning"].strip():
            raise ValueError("MEANING_MISMATCH")
    if seen != set(expected):
        raise ValueError("CARD_MISMATCH")
    return output.model_dump(mode="json")
