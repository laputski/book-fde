from __future__ import annotations

from dataclasses import dataclass

FAST_LANGUAGES = frozenset({"de", "en", "nl", "pl"})   # Latin script, fewer tokens
TIERS = ("batch", "flash", "pro")


@dataclass(frozen=True)
class Shipment:
    doc_id: str
    pages: int
    language: str
    ocr_confidence: float      # 0..1, the confidence of page recognition
    deadline_s: float          # seconds until the result is needed
    attempt: int = 1


def route(doc: Shipment) -> str:
    """A deterministic choice of tier: the same input yields the same tier."""
    if doc.attempt > 1:
        return "pro"           # a retry goes to the upper tier
    if doc.deadline_s > 86_400:
        return "batch"         # more than a day to spare: batch is cheaper
    if doc.pages > 4 or doc.ocr_confidence < 0.75:
        return "pro"
    if doc.language not in FAST_LANGUAGES:
        return "pro"
    return "flash"


def mix(docs: list[Shipment]) -> dict[str, float]:
    """Tier shares over a corpus, used to compute the cost of a day."""
    counts: dict[str, int] = dict.fromkeys(TIERS, 0)
    for doc in docs:
        counts[route(doc)] += 1
    return {tier: round(n / len(docs), 3) for tier, n in counts.items()}


if __name__ == "__main__":
    corpus = [
        Shipment("d1", 2, "de", 0.95, 8.0),
        Shipment("d2", 2, "pl", 0.92, 8.0),
        Shipment("d3", 6, "de", 0.95, 8.0),
        Shipment("d4", 2, "zh", 0.90, 8.0),
        Shipment("d5", 3, "en", 0.60, 8.0),
        Shipment("d6", 1, "nl", 0.99, 172_800.0),
        Shipment("d7", 2, "de", 0.95, 8.0, attempt=2),
        Shipment("d8", 3, "en", 0.88, 8.0),
    ]
    assert route(corpus[0]) == "flash" and route(corpus[7]) == "flash"
    assert route(corpus[2]) == "pro"        # six pages
    assert route(corpus[3]) == "pro"        # a language outside the fast set
    assert route(corpus[4]) == "pro"        # poor recognition
    assert route(corpus[5]) == "batch"      # the result is needed in two days
    assert route(corpus[6]) == "pro"        # a retry on the upper tier: costlier but more accurate
    assert route(Shipment("d9", 1, "nl", 0.99, 7_200.0)) == "flash"    # batch takes up to a day: too late
    assert route(corpus[0]) == route(corpus[0])
    shares = mix(corpus)
    assert shares == {"batch": 0.125, "flash": 0.375, "pro": 0.5}
    print("tier shares over the corpus:", shares)
