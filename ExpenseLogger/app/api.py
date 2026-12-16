
import os
import hmac
import math
import pandas as pd

from typing import List, Optional

from fastapi import FastAPI, HTTPException, Security, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security.api_key import APIKeyHeader
from pydantic import BaseModel

from core.intent_matcher import IntentMatcher
from core.entity_extractor import EntityExtractor
from core.date_parser import DateParser
from core.executor import Executor


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

app = FastAPI(
    title="AlphaQuery Expense NLP API",
    description="Natural-language querying for personal expense transactions.",
    version="1.0.0",
)

# Configure allowed browser origins through CORS_ORIGINS.
# Example:
# CORS_ORIGINS=http://localhost:3000,https://your-frontend.example.com

cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)


# --------------------------------------------------
# API KEY AUTHENTICATION
# --------------------------------------------------

API_KEY = os.getenv("API_KEY")

api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False
)


def verify_key(key: str = Security(api_key_header)):
    """
    Validate the API key.

    There is deliberately no insecure default key.
    Configure API_KEY in the environment before using
    protected endpoints.
    """

    if not API_KEY:
        raise HTTPException(
            status_code=503,
            detail="API authentication is not configured."
        )

    if not key or not hmac.compare_digest(key, API_KEY):
        raise HTTPException(
            status_code=403,
            detail="Invalid or missing API key."
        )

    return key


# --------------------------------------------------
# NLP COMPONENTS
# --------------------------------------------------

intent_matcher = IntentMatcher()
entity_extractor = EntityExtractor()
date_parser = DateParser()


# --------------------------------------------------
# IN-MEMORY EXECUTOR
# --------------------------------------------------

executor = Executor.__new__(Executor)

executor.df = pd.DataFrame(
    columns=[
        "date",
        "amount",
        "category",
        "merchant",
        "description"
    ]
)


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class Transaction(BaseModel):
    date: str
    amount: float
    category: str
    merchant: str
    description: Optional[str] = ""


class SyncRequest(BaseModel):
    transactions: List[Transaction]


class SyncCategoriesRequest(BaseModel):
    categories: List[str]


# --------------------------------------------------
# TRANSACTION SYNC
# --------------------------------------------------

@app.post("/sync")
def sync_transactions(
    body: SyncRequest,
    _: str = Security(verify_key)
):

    if not body.transactions:
        raise HTTPException(
            status_code=400,
            detail="No transactions provided."
        )

    records = []

    for index, transaction in enumerate(body.transactions):

        category = transaction.category.strip()
        merchant = transaction.merchant.strip()

        if not category:
            raise HTTPException(
                status_code=422,
                detail=f"Transaction {index}: category cannot be empty."
            )

        if not merchant:
            raise HTTPException(
                status_code=422,
                detail=f"Transaction {index}: merchant cannot be empty."
            )

        if not math.isfinite(transaction.amount):
            raise HTTPException(
                status_code=422,
                detail=f"Transaction {index}: amount must be finite."
            )

        records.append({
            "date": transaction.date,
            "amount": transaction.amount,
            "category": category,
            "merchant": merchant,
            "description": transaction.description or ""
        })

    df = pd.DataFrame(records)

    parsed_dates = pd.to_datetime(
        df["date"],
        errors="coerce"
    )

    invalid_dates = parsed_dates.isna()

    if invalid_dates.any():
        invalid_indices = invalid_dates[invalid_dates].index.tolist()

        raise HTTPException(
            status_code=422,
            detail={
                "message": "One or more transactions contain invalid dates.",
                "invalid_transaction_indices": invalid_indices
            }
        )

    df["date"] = parsed_dates

    # Replace in-memory transaction data only after validation succeeds.
    executor.df = df

    unique_categories = (
        df["category"]
        .dropna()
        .unique()
        .tolist()
    )

    unique_merchants = (
        df["merchant"]
        .dropna()
        .str.lower()
        .unique()
        .tolist()
    )

    entity_extractor.register_categories(unique_categories)
    entity_extractor.register_merchants(unique_merchants)

    return {
        "status": "ok",
        "loaded": len(df),
        "categories": sorted(
            set(category.lower() for category in unique_categories)
        )
    }


# --------------------------------------------------
# CATEGORY SYNC
# --------------------------------------------------

@app.post("/sync-categories")
def sync_categories(
    body: SyncCategoriesRequest,
    _: str = Security(verify_key)
):

    if not body.categories:
        raise HTTPException(
            status_code=400,
            detail="No categories provided."
        )

    cleaned_categories = [
        category.strip()
        for category in body.categories
        if category and category.strip()
    ]

    if not cleaned_categories:
        raise HTTPException(
            status_code=422,
            detail="At least one non-empty category is required."
        )

    entity_extractor.register_categories(cleaned_categories)

    return {
        "status": "ok",
        "registered": sorted(
            entity_extractor.get_known_categories()
        )
    }


# --------------------------------------------------
# NATURAL LANGUAGE QUERY
# --------------------------------------------------

@app.get("/query")
def process_query(
    q: str = Query(..., min_length=1, max_length=500),
    _: str = Security(verify_key)
):

    if not q.strip():
        raise HTTPException(
            status_code=422,
            detail="Query cannot be empty."
        )

    if executor.df is None or executor.df.empty:
        raise HTTPException(
            status_code=503,
            detail="No data loaded. Sync transactions before querying."
        )

    intent_result = intent_matcher.match_intent(q)

    entities = entity_extractor.extract(q)

    start_date, end_date = date_parser.parse(q)

    result = executor.execute(
        intent=intent_result["intent"],
        entities=entities,
        start_date=start_date,
        end_date=end_date
    )

    return {
        "query": q,
        "intent": intent_result,
        "entities": entities,
        "start_date": str(start_date) if start_date else None,
        "end_date": str(end_date) if end_date else None,
        "result": result
    }


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health():

    rows = (
        len(executor.df)
        if executor.df is not None
        else 0
    )

    return {
        "status": "ok",
        "rows_loaded": rows,
        "known_categories": sorted(
            entity_extractor.get_known_categories()
        )
    }
