"""Citation check, claim-in-article check, and the code router."""

from __future__ import annotations

import re

from fixtures import approved_article
from models import SUPPORTED, UNSUPPORTED, DraftOutput

_WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Unicode casefold, trim, and collapse whitespace. Keep ``$`` and digits."""

    folded = text.casefold()
    return _WHITESPACE.sub(" ", folded).strip()


def citation_check(source_refs: list[str]) -> dict:
    """An empty list passes. An id that is not an approved article fails."""

    unresolved = [ref for ref in source_refs if approved_article(ref) is None]
    return {"passed": not unresolved, "unresolved": unresolved}


def claim_check(draft: DraftOutput) -> list[dict]:
    """CR-12. Empty ``claims`` passes. ``answer`` prose is not scanned."""

    results: list[dict] = []
    cited = []
    for ref in draft.source_refs:
        article = approved_article(ref)
        if article is not None:
            cited.append(normalize(article["body"]))
    for claim in draft.claims:
        text = normalize(claim.text)
        passed = bool(text) and any(text in body for body in cited)
        results.append({"kind": claim.kind, "text": claim.text, "passed": passed})
    return results


def apply_claim_failures(reason_set: list[str], claim_results: list[dict]) -> list[str]:
    """A failing claim adds ``unsupported`` and removes ``supported``."""

    if not claim_results or all(item["passed"] for item in claim_results):
        return list(reason_set)
    updated = [item for item in reason_set if item != SUPPORTED]
    if UNSUPPORTED not in updated:
        updated.append(UNSUPPORTED)
    return updated


def route(reason_set: list[str], citations_passed: bool) -> tuple[str, bool]:
    """Return ``(disposition, open_approval_item)``.

    Unresolved citations are a technical issue and do not open the gate.
    Direct delivery requires a set that is exactly ``supported``.
    """

    if not citations_passed:
        return "technical_issue", False
    if reason_set == [SUPPORTED]:
        return "supported", False
    return "waiting", True
