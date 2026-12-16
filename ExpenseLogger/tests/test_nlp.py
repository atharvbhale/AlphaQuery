
import os
from datetime import datetime, timedelta

os.environ["API_KEY"] = "local-alphaquery-test-key"

import pytest
from app import api


@pytest.fixture(autouse=True)
def reset_nlp_entities():
    """Keep entity registrations isolated between tests."""
    api.entity_extractor.register_categories([])
    api.entity_extractor.register_merchants([])

    yield

    api.entity_extractor.register_categories([])
    api.entity_extractor.register_merchants([])


# --------------------------------------------------
# INTENT CLASSIFICATION
# --------------------------------------------------

@pytest.mark.parametrize(
    "query, expected_intent",
    [
        ("How much did I spend yesterday?", "total_spend"),
        ("What is my total spending?", "total_spend"),
        ("Show all my transactions", "list_transactions"),
        ("Find all expenses", "list_transactions"),
        ("Where do I spend the most?", "top_category"),
        ("What is my biggest expense?", "top_category"),
        ("Compare my spending this month vs last month", "compare_periods"),
        ("Compare expenses", "compare_periods"),
        ("What is my average spend?", "average_spend"),
        ("Average monthly spending", "average_spend"),
    ],
)
def test_keyword_intent_classification(query, expected_intent):
    result = api.intent_matcher.match_intent(query)

    assert result["intent"] == expected_intent
    assert result["source"] == "keyword"


def test_intent_result_contains_expected_fields():
    result = api.intent_matcher.match_intent("How much did I spend?")

    assert "intent" in result
    assert "score" in result
    assert "margin" in result
    assert "source" in result


# --------------------------------------------------
# ENTITY EXTRACTION
# --------------------------------------------------

def test_extract_known_merchant():
    api.entity_extractor.register_merchants(["swiggy", "uber"])

    result = api.entity_extractor.extract("Show my Swiggy transactions")

    assert result["merchant"] == "swiggy"


def test_extract_merchant_alias():
    result = api.entity_extractor.extract("Show my Uber Eats transactions")

    assert result["merchant"] == "swiggy"


def test_extract_known_category():
    api.entity_extractor.register_categories(["Food", "Transport"])

    result = api.entity_extractor.extract("Show my Food expenses")

    assert result["category"] == "Food"


def test_extract_amount_above():
    result = api.entity_extractor.extract("Show expenses above 500")

    assert result["amount"] == 500


def test_extract_amount_over():
    result = api.entity_extractor.extract("Find transactions over 1200")

    assert result["amount"] == 1200


def test_extract_amount_more_than():
    result = api.entity_extractor.extract("Show expenses more than 750")

    assert result["amount"] == 750


def test_extract_returns_none_when_no_entities_found():
    result = api.entity_extractor.extract("Show all my transactions")

    assert result == {
        "category": None,
        "merchant": None,
        "amount": None,
    }


# --------------------------------------------------
# DATE PARSING
# --------------------------------------------------

def test_parse_specific_date():
    start, end = api.date_parser.parse("Show expenses on September 2, 2025")

    assert start == datetime(2025, 9, 2, 0, 0, 0)
    assert end == datetime(2025, 9, 2, 23, 59, 59)


def test_parse_between_two_months():
    start, end = api.date_parser.parse(
        "Show expenses between January 2025 and March 2025"
    )

    assert start == datetime(2025, 1, 1, 0, 0, 0)
    assert end == datetime(2025, 3, 31, 23, 59, 59)


def test_parse_standalone_year():
    start, end = api.date_parser.parse("Show expenses in 2024")

    assert start == datetime(2024, 1, 1, 0, 0, 0)
    assert end == datetime(2024, 12, 31, 23, 59, 59)


def test_parse_last_seven_days():
    before = datetime.now()

    start, end = api.date_parser.parse("Show expenses for the last 7 days")

    after = datetime.now()

    assert start.date() == (before - timedelta(days=6)).date()
    assert end.date() == after.date()
    assert start.hour == 0
    assert end.hour == 23


def test_parse_empty_query():
    assert api.date_parser.parse("") == (None, None)


def test_parse_unrecognised_date_query():
    assert api.date_parser.parse("show my favourite transactions") == (None, None)
