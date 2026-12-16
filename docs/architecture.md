# AlphaQuery architecture notes

## Scope of this document

This document describes the backend implementation currently present in this repository. The original academic project also had an Android client, but Android source code is not included in this repository snapshot.

## Current request flow

```mermaid
flowchart TD
    A[Client request] --> B[FastAPI API]
    B --> C[IntentMatcher]
    B --> D[EntityExtractor]
    B --> E[DateParser]
    C --> F[Executor]
    D --> F
    E --> F
    F --> G[Pandas DataFrame]
    G --> H[JSON response]
```

The API module constructs the intent matcher, entity extractor and date parser at startup. The executor is initialised with an empty Pandas DataFrame. The `/sync` endpoint replaces that in-memory DataFrame with the submitted transaction batch and registers its categories and merchants.

## Components

| Component | Current responsibility |
|---|---|
| `app/api.py` | FastAPI routes, request models, API-key dependency and in-memory sync |
| `core/intent_matcher.py` | Keyword rules and Sentence-BERT template similarity |
| `core/entity_extractor.py` | Merchant aliases, known merchant/category matching and amount threshold extraction |
| `core/date_parser.py` | Common date expressions, explicit date patterns and dateparser fallback |
| `core/executor.py` | Pandas filtering, aggregation, listing and period comparison |
| `data/intent_templates.json` | Example phrases grouped by supported intent |

## Current API routes

- `GET /health`: reports service status, loaded row count and known categories.
- `POST /sync`: parses and loads a transaction batch into the process's in-memory DataFrame.
- `POST /sync-categories`: registers category names.
- `GET /query`: classifies a question, extracts entities and dates, and executes the resulting query.

## Current design constraints observed in source

1. Transaction data is held in a process-global in-memory DataFrame; it is not durable across restarts.
2. The current data model has no user or tenant identifier. It should not be treated as safe for multiple users.
3. The API module defines a development API-key fallback. Deployment configuration needs to fail closed when a secret is absent.
4. CORS currently allows all origins.
5. The period-comparison executor calculates the previous month. The date parser also recognises year-comparison phrases, so year-over-year comparison needs a dedicated implementation and tests.
6. The query endpoint uses GET with the natural-language query in a URL parameter. A POST request body may be preferable for longer or more sensitive queries.

These are observations from the checked-in code, not claims about any external hosted deployment.

## Proposed evolution (not yet implemented)

- Introduce explicit configuration and fail-fast secret validation.
- Restrict CORS to configured client origins.
- Add typed tests for intent, entity, date and executor behaviour.
- Introduce durable persistence and tenant-scoped transaction access.
- Add a reproducible evaluation dataset and benchmark scripts.
- Document deployment and operational assumptions.
