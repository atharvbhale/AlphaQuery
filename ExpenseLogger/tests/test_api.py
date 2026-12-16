
import os
from datetime import datetime

import pandas as pd
import pytest
from fastapi.testclient import TestClient

# Configure the key before importing the API module.
os.environ["API_KEY"] = "local-alphaquery-test-key"

from app import api


client = TestClient(api.app)

HEADERS = {
    "X-API-Key": "local-alphaquery-test-key"
}

SAMPLE_TRANSACTIONS = [
    {
        "date": "2026-12-01",
        "amount": 450,
        "category": "Food",
        "merchant": "Swiggy",
        "description": "Dinner"
    },
    {
        "date": "2026-12-02",
        "amount": 1200,
        "category": "Transport",
        "merchant": "Uber",
        "description": "Cab"
    },
    {
        "date": "2026-12-03",
        "amount": 350,
        "category": "Food",
        "merchant": "Zomato",
        "description": "Lunch"
    }
]


@pytest.fixture(autouse=True)
def reset_application_state():
    """Reset in-memory application data before and after each test."""

    api.executor.df = pd.DataFrame(
        columns=[
            "date",
            "amount",
            "category",
            "merchant",
            "description"
        ]
    )

    api.entity_extractor.register_categories([])
    api.entity_extractor.register_merchants([])

    yield

    api.executor.df = pd.DataFrame(
        columns=[
            "date",
            "amount",
            "category",
            "merchant",
            "description"
        ]
    )

    api.entity_extractor.register_categories([])
    api.entity_extractor.register_merchants([])


# --------------------------------------------------
# HEALTH AND AUTHENTICATION
# --------------------------------------------------

def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["rows_loaded"] == 0


def test_query_requires_api_key():
    response = client.get(
        "/query",
        params={"q": "How much did I spend?"}
    )

    assert response.status_code == 403


def test_sync_requires_api_key():
    response = client.post(
        "/sync",
        json={"transactions": SAMPLE_TRANSACTIONS}
    )

    assert response.status_code == 403


# --------------------------------------------------
# TRANSACTION SYNC
# --------------------------------------------------

def test_sync_transactions_successfully():
    response = client.post(
        "/sync",
        json={"transactions": SAMPLE_TRANSACTIONS},
        headers=HEADERS
    )

    assert response.status_code == 200

    result = response.json()

    assert result["status"] == "ok"
    assert result["loaded"] == 3
    assert "food" in result["categories"]
    assert "transport" in result["categories"]

    assert len(api.executor.df) == 3


def test_sync_rejects_empty_transactions():
    response = client.post(
        "/sync",
        json={"transactions": []},
        headers=HEADERS
    )

    assert response.status_code == 400


def test_sync_rejects_invalid_dates_without_replacing_existing_data():
    initial_response = client.post(
        "/sync",
        json={"transactions": SAMPLE_TRANSACTIONS},
        headers=HEADERS
    )

    assert initial_response.status_code == 200

    original_data = api.executor.df.copy()

    invalid_transactions = [
        {
            "date": "not-a-valid-date",
            "amount": 500,
            "category": "Food",
            "merchant": "Swiggy",
            "description": "Invalid date"
        }
    ]

    response = client.post(
        "/sync",
        json={"transactions": invalid_transactions},
        headers=HEADERS
    )

    assert response.status_code == 422
    assert api.executor.df.equals(original_data)


# --------------------------------------------------
# QUERY VALIDATION
# --------------------------------------------------

def test_query_without_data_returns_503():
    response = client.get(
        "/query",
        params={"q": "How much did I spend?"},
        headers=HEADERS
    )

    assert response.status_code == 503


# --------------------------------------------------
# BASIC QUERY FUNCTIONALITY
# --------------------------------------------------

def load_sample_transactions():
    response = client.post(
        "/sync",
        json={"transactions": SAMPLE_TRANSACTIONS},
        headers=HEADERS
    )

    assert response.status_code == 200


def test_total_spending_query():
    load_sample_transactions()

    response = client.get(
        "/query",
        params={"q": "How much did I spend?"},
        headers=HEADERS
    )

    assert response.status_code == 200
    assert response.json()["result"] == 2000


def test_category_filter_query():
    load_sample_transactions()

    response = client.get(
        "/query",
        params={"q": "How much did I spend on Food?"},
        headers=HEADERS
    )

    assert response.status_code == 200
    assert response.json()["result"] == 800


def test_merchant_filter_query():
    load_sample_transactions()

    response = client.get(
        "/query",
        params={"q": "How much did I spend at Swiggy?"},
        headers=HEADERS
    )

    assert response.status_code == 200
    assert response.json()["result"] == 450


def test_combined_merchant_and_category_filter():
    load_sample_transactions()

    response = client.get(
        "/query",
        params={"q": "How much did I spend at Swiggy on Food?"},
        headers=HEADERS
    )

    assert response.status_code == 200
    assert response.json()["result"] == 450


# --------------------------------------------------
# PERIOD COMPARISON
# --------------------------------------------------

def test_year_over_year_comparison():
    current_year = datetime.now().year
    previous_year = current_year - 1

    transactions = [
        {
            "date": f"{current_year}-01-15",
            "amount": 1000,
            "category": "Food",
            "merchant": "Swiggy",
            "description": "Current year"
        },
        {
            "date": f"{previous_year}-01-15",
            "amount": 500,
            "category": "Food",
            "merchant": "Swiggy",
            "description": "Previous year January"
        },
        {
            "date": f"{previous_year}-12-15",
            "amount": 300,
            "category": "Food",
            "merchant": "Swiggy",
            "description": "Previous year December"
        }
    ]

    response = client.post(
        "/sync",
        json={"transactions": transactions},
        headers=HEADERS
    )

    assert response.status_code == 200

    query_response = client.get(
        "/query",
        params={
            "q": "Compare my spending this year vs last year"
        },
        headers=HEADERS
    )

    assert query_response.status_code == 200

    result = query_response.json()["result"]

    assert result[str(current_year)] == 1000
    assert result[str(previous_year)] == 800


def test_month_over_month_comparison():
    api.executor.df = pd.DataFrame([
        {
            "date": pd.Timestamp("2026-12-05"),
            "amount": 1000,
            "category": "Food",
            "merchant": "Swiggy",
            "description": "December transaction"
        },
        {
            "date": pd.Timestamp("2026-11-05"),
            "amount": 700,
            "category": "Food",
            "merchant": "Swiggy",
            "description": "November transaction"
        }
    ])

    result = api.executor._compare_periods(
        datetime(2026, 12, 1),
        datetime(2026, 12, 31, 23, 59, 59),
        {}
    )

    assert result["2026-12"] == 1000
    assert result["2026-11"] == 700


def test_custom_date_range_comparison():
    api.executor.df = pd.DataFrame([
        {
            "date": pd.Timestamp("2026-12-10"),
            "amount": 1000,
            "category": "Food",
            "merchant": "Swiggy",
            "description": "Current period"
        },
        {
            "date": pd.Timestamp("2026-12-09"),
            "amount": 600,
            "category": "Food",
            "merchant": "Swiggy",
            "description": "Previous period"
        }
    ])

    result = api.executor._compare_periods(
        datetime(2026, 12, 10, 0, 0, 0),
        datetime(2026, 12, 10, 23, 59, 59),
        {}
    )

    assert result["2026-12-10 to 2026-12-10"] == 1000
    assert result["2026-12-09 to 2026-12-09"] == 600


# --------------------------------------------------
# REGRESSION: AMOUNT FILTER IN COMPARISONS
# --------------------------------------------------

def test_comparison_applies_amount_threshold_to_both_periods():
    api.executor.df = pd.DataFrame([
        {
            "date": pd.Timestamp("2026-12-05"),
            "amount": 1000,
            "category": "Food",
            "merchant": "Swiggy",
            "description": "Current qualifying transaction"
        },
        {
            "date": pd.Timestamp("2026-12-06"),
            "amount": 400,
            "category": "Food",
            "merchant": "Swiggy",
            "description": "Current below threshold"
        },
        {
            "date": pd.Timestamp("2026-11-05"),
            "amount": 800,
            "category": "Food",
            "merchant": "Swiggy",
            "description": "Previous qualifying transaction"
        },
        {
            "date": pd.Timestamp("2026-11-06"),
            "amount": 300,
            "category": "Food",
            "merchant": "Swiggy",
            "description": "Previous below threshold"
        }
    ])

    result = api.executor._compare_periods(
        datetime(2026, 12, 1),
        datetime(2026, 12, 31, 23, 59, 59),
        {"amount": 500}
    )

    assert result["2026-12"] == 1000
    assert result["2026-11"] == 800
