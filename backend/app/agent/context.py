# Author: WangLei
# Email: WangLei1578@outlook.com
# Date: 2026-11-03


def source_context(reading):
    cards, sources = [], []
    for card in reading.cards_snapshot:
        snapshot = card["card_snapshot"]
        reference = snapshot["source_reference"]
        source_id = ":".join(
            (
                reference["source_id"],
                card["card_id"],
                card["orientation"],
                snapshot["content_version"],
            )
        )
        excerpt = snapshot[card["orientation"] + "_meaning"]
        cards.append(
            {
                k: card[k]
                for k in ("card_id", "name", "position_index", "position_name", "orientation")
            }
            | {"traditional_meaning": excerpt, "source_id": source_id}
        )
        url = reference.get("reversed_url") if card["orientation"] == "reversed" else None
        sources.append(
            {
                "source_id": source_id,
                "card_id": card["card_id"],
                "orientation": card["orientation"],
                "excerpt": excerpt,
                "reference": {**reference, "url": url or reference["url"]},
                "content_version": snapshot["content_version"],
            }
        )
    return cards, sources
