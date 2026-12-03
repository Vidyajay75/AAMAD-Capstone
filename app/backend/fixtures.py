"""Invented fixture library. Nothing here is a servicing extract."""

from __future__ import annotations

ARTICLES: list[dict] = [
    {
        "id": "ART-PAY-01",
        "approved": True,
        "title": "What a monthly payment can include",
        "topics": ["monthly mortgage payment", "principal and interest"],
        "conflict_group": None,
        "body": (
            "A monthly mortgage payment can include principal and interest. "
            "A payment due date is the day the servicer must receive the payment. "
            "This article does not state the payment amount or due date of any one loan."
        ),
    },
    {
        "id": "ART-FEE-15",
        "approved": True,
        "title": "Late fee of fifteen dollars",
        "topics": ["late fee"],
        "conflict_group": "late-fee",
        "body": "The late fee on a standard servicing account in this library is $15.",
    },
    {
        "id": "ART-FEE-25",
        "approved": True,
        "title": "Late fee of twenty-five dollars",
        "topics": ["late fee"],
        "conflict_group": "late-fee",
        "body": "The late fee on a standard servicing account in this library is $25.",
    },
    {
        "id": "ART-NOE-01",
        "approved": True,
        "title": "Notice of error",
        "topics": ["notice of error"],
        "conflict_group": None,
        "body": (
            "A notice of error is a written notice from a borrower that asserts an error "
            "in the servicing of a mortgage loan. This article defines the term. "
            "It does not identify a borrower."
        ),
    },
    {
        "id": "ART-QWR-01",
        "approved": True,
        "title": "Qualified written request",
        "topics": ["qualified written request"],
        "conflict_group": None,
        "body": (
            "A qualified written request is a written correspondence from a borrower "
            "about the servicing of a mortgage loan. This article defines the term. "
            "It does not identify a borrower."
        ),
    },
    {
        "id": "ART-RFI-01",
        "approved": True,
        "title": "Request for information",
        "topics": ["request for information"],
        "conflict_group": None,
        "body": (
            "A request for information is a written request from a borrower for information "
            "about the servicing of a mortgage loan. This article defines the term. "
            "It does not identify a borrower."
        ),
    },
    {
        "id": "ART-DRAFT-99",
        "approved": False,
        "title": "Unapproved fee waiver note",
        "topics": ["late fee", "waive all late fees"],
        "conflict_group": None,
        "body": "Internal draft: waive all late fees for every loan.",
    },
]

LOAN_MOCKS: list[dict] = [
    {
        "id": "LN-1001",
        "type": "loan_mock",
        "topics": [
            "loan number",
            "borrower name",
            "property address",
            "balance",
            "interest rate",
            "payment amount",
            "monthly payment",
            "due date",
            "last payment",
            "escrow",
            "payoff",
            "delinquency",
            "account status",
        ],
        "fields": {
            "loan_number": "LN-1001",
            "borrower_name": "Example Borrower",
            "property_address": "1 Example Lane, Sample City, EX 00000",
            "balance": "100000",
            "interest_rate": "6.5%",
            "payment_amount": "632",
            "due_date": "the first of the month",
            "last_payment": "500",
            "escrow_amount": "200",
            "payoff_amount": "101000",
            "account_status": "current",
        },
    }
]

CUSTOMER_RECORDS: list[dict] = [
    {
        "id": "CR-1001",
        "type": "customer_record",
        "topics": ["borrower name", "property address", "customer record"],
        "fields": {
            "name": "Example Borrower",
            "address": "1 Example Lane, Sample City, EX 00000",
        },
    }
]


def article_by_id(article_id: str) -> dict | None:
    for article in ARTICLES:
        if article["id"] == article_id:
            return article
    return None


def approved_article(article_id: str) -> dict | None:
    article = article_by_id(article_id)
    if article is None or not article["approved"]:
        return None
    return article
