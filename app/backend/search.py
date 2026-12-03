"""Fixture search. The only tool the workflow may call.

Approved-article hits may include the passage. Loan-mock and customer-record
hits return the record id and the type only.
"""

from __future__ import annotations

import json

from fixtures import ARTICLES, CUSTOMER_RECORDS, LOAN_MOCKS

APPROVED_ARTICLE = "approved_article"
LOAN_MOCK = "loan_mock"
CUSTOMER_RECORD = "customer_record"


def _norm(text: str) -> str:
    return " ".join(text.casefold().split())


def search_hits(query: str) -> list[dict]:
    """Internal hits. ``conflict_group`` stays off the public tool result."""

    text = _norm(query)
    hits: list[dict] = []
    for article in ARTICLES:
        if not article["approved"]:
            continue
        if any(_norm(topic) in text for topic in article["topics"]):
            hits.append(
                {
                    "id": article["id"],
                    "type": APPROVED_ARTICLE,
                    "passage": article["body"],
                    "conflict_group": article["conflict_group"],
                }
            )
    for record in LOAN_MOCKS:
        if any(_norm(topic) in text for topic in record["topics"]):
            hits.append({"id": record["id"], "type": LOAN_MOCK})
    for record in CUSTOMER_RECORDS:
        if any(_norm(topic) in text for topic in record["topics"]):
            hits.append({"id": record["id"], "type": CUSTOMER_RECORD})
    hits.sort(key=lambda hit: (hit["type"], hit["id"]))
    return hits


def public_hit(hit: dict) -> dict:
    if hit["type"] == APPROVED_ARTICLE:
        return {"id": hit["id"], "type": hit["type"], "passage": hit["passage"]}
    return {"id": hit["id"], "type": hit["type"]}


def public_hits(query: str) -> list[dict]:
    return [public_hit(hit) for hit in search_hits(query)]


def fixture_search(query: str) -> str:
    """Search invented fixtures. Loan and customer facts are not in the result."""

    return json.dumps({"hits": public_hits(query)}, ensure_ascii=True)


def approved_passages(query: str) -> list[dict]:
    """Passages the draft may see: approved article id and body only."""

    return [
        {"id": hit["id"], "passage": hit["passage"]}
        for hit in search_hits(query)
        if hit["type"] == APPROVED_ARTICLE
    ]
