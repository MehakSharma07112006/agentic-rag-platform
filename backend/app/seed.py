"""Seed a small but realistic engineering corpus + golden eval dataset on first run.

Covers all four router domains (docs, code, migration, runbook) so routing, planning,
hybrid retrieval, citations and evaluation are all demonstrable out of the box.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models import Document, EvalDataset, EvalItem
from app.ingestion import pipeline

SAMPLE_DOCS = [
    {
        "title": "Payments API Overview",
        "source_type": "markdown",
        "domain": "docs",
        "text": """# Payments API Overview
The Payments API lets you create charges, refunds and payouts.

## Authentication
All requests must include an `Authorization: Bearer <API_KEY>` header. Keys are issued per environment (test, live).

## Creating a charge
POST /v1/charges with amount (in cents), currency, and a source token. The response includes a charge id and status.

## Idempotency
Send an `Idempotency-Key` header to safely retry create-charge requests without double-charging customers.
""",
    },
    {
        "title": "charges.py",
        "source_type": "code",
        "domain": "code",
        "text": """import requests

class PaymentsClient:
    def __init__(self, api_key: str, base_url: str = "https://api.example.com/v1"):
        self.api_key = api_key
        self.base_url = base_url

    def create_charge(self, amount_cents: int, currency: str, source: str, idempotency_key: str = None):
        headers = {"Authorization": f"Bearer {self.api_key}"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        payload = {"amount": amount_cents, "currency": currency, "source": source}
        resp = requests.post(f"{self.base_url}/charges", json=payload, headers=headers)
        resp.raise_for_status()
        return resp.json()

    def refund_charge(self, charge_id: str):
        headers = {"Authorization": f"Bearer {self.api_key}"}
        resp = requests.post(f"{self.base_url}/charges/{charge_id}/refund", headers=headers)
        return resp.json()
""",
    },
    {
        "title": "Migrating from API v1 to v2",
        "source_type": "markdown",
        "domain": "migration",
        "text": """# Migrating from API v1 to v2
API v2 introduces several breaking changes. Plan migration carefully.

## Breaking changes
- The `amount` field is now in cents (integer) instead of dollars (float).
- The `/charges` endpoint moved from `/v1/charges` to `/v2/payments`.
- Authentication now requires `Authorization: Bearer` instead of the `X-Api-Key` header.
- The `customer_email` field was renamed to `receipt_email`.

## Files that need changes
- Update `charges.py` to send integer cents and the new Bearer header.
- Update the base URL constant in `PaymentsClient` from `/v1` to `/v2`.
- Replace all `customer_email` references with `receipt_email`.

## Deprecation timeline
v1 will be shut down 90 days after v2 GA. Migrate before the cutoff to avoid outages.
""",
    },
    {
        "title": "Payments Service Runbook",
        "source_type": "markdown",
        "domain": "runbook",
        "text": """# Payments Service Runbook
Operational guide for the payments service on-call engineer.

## High error rate on /charges
1. Check the upstream processor status page.
2. Inspect the `payments-api` dashboard for 5xx spikes.
3. If the processor is down, enable the `queue_charges` feature flag to buffer requests.

## Rolling back a bad deploy
Run `deploy rollback payments-api --to-previous`. Confirm the version, then watch error rate for 10 minutes.

## Rotating API keys
Use `secrets rotate payments-api-key`. Update the key in the secrets manager and restart the service to pick up the new value.
""",
    },
    {
        "title": "Webhooks Guide",
        "source_type": "markdown",
        "domain": "docs",
        "text": """# Webhooks Guide
Webhooks notify your system when events happen, such as `charge.succeeded` or `charge.refunded`.

## Verifying signatures
Each webhook includes a `Signature` header. Compute an HMAC-SHA256 of the raw body using your webhook secret and compare.

## Retries
Failed webhook deliveries are retried with exponential backoff for up to 24 hours.
""",
    },
]

GOLDEN_ITEMS = [
    {
        "question": "How do I authenticate requests to the Payments API?",
        "expected_answer": "Include an Authorization: Bearer <API_KEY> header.",
        "relevant_refs": ["Authentication", "Bearer", "Payments API Overview"],
    },
    {
        "question": "What breaks if we migrate from API v1 to v2 and which files need changes?",
        "expected_answer": "amount becomes integer cents, endpoint moves to /v2/payments, Bearer auth, customer_email renamed; update charges.py and the base URL.",
        "relevant_refs": ["Migrating from API v1 to v2", "Breaking changes", "Files that need changes"],
    },
    {
        "question": "How do I create a charge in code with idempotency?",
        "expected_answer": "Call create_charge with an idempotency_key; it sets the Idempotency-Key header.",
        "relevant_refs": ["charges.py", "create_charge", "Idempotency"],
    },
    {
        "question": "What should on-call do when there is a high error rate on charges?",
        "expected_answer": "Check the processor status, inspect the dashboard, enable queue_charges flag if the processor is down.",
        "relevant_refs": ["Runbook", "High error rate", "queue_charges"],
    },
    {
        "question": "How are webhook signatures verified?",
        "expected_answer": "Compute HMAC-SHA256 of the raw body with the webhook secret and compare to the Signature header.",
        "relevant_refs": ["Webhooks", "signatures", "HMAC"],
    },
]


def seed_if_empty(db: Session) -> None:
    if db.query(Document).count() > 0:
        return
    for d in SAMPLE_DOCS:
        pipeline.ingest_text(db, d["text"], d["title"], d["source_type"], d["domain"])

    ds = EvalDataset(name="Payments Golden Set")
    db.add(ds)
    db.flush()
    for it in GOLDEN_ITEMS:
        db.add(EvalItem(
            dataset_id=ds.id,
            question=it["question"],
            expected_answer=it["expected_answer"],
            relevant_refs=it["relevant_refs"],
        ))
    db.commit()
    print("[seed] sample corpus + golden dataset created")
