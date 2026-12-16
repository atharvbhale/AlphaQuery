# AlphaQuery

> Ask your personal-finance questions in plain English.

AlphaQuery is a final-year engineering project developed by a four-member team at Nitte Meenakshi Institute of Technology. It explores natural-language querying over personal expense data.

This repository is a **portfolio fork** of the original team project. It preserves the original project attribution. Portfolio improvements will be documented separately so readers can distinguish the original academic implementation from subsequent work in this fork.

## Repository status

- The Python NLP backend source is included under [`ExpenseLogger/`](ExpenseLogger/).
- The original project also included an Android application (Kotlin and Jetpack Compose). Android source is **not present in this repository snapshot**.
- The backend currently uses an in-memory Pandas DataFrame for transaction data. It is a prototype, not a production multi-user financial service.
- The performance figures below are reported in the original project documentation; they have not yet been independently reproduced in this fork.

## What the project does

The backend accepts transactions synced by a client and processes natural-language questions using a combination of deterministic keyword rules, Sentence-BERT similarity, entity matching, date parsing and Pandas aggregation.

Supported query intents in the current implementation:

- `total_spend`
- `list_transactions`
- `top_category`
- `compare_periods`
- `average_spend`

Example questions:

- “How much did I spend on food last month?”
- “Show Amazon transactions above 1000”
- “Where did I spend the most?”
- “Compare this month and last month”

## Architecture

See [the architecture and request-flow notes](docs/architecture.md).

```text
Client (original Android app; source not included here)
                    |
                    | REST API
                    v
             FastAPI backend
                    |
          +---------+----------+
          |         |          |
       Intent    Entity      Date
       matcher   extractor   parser
          |         |          |
          +---------+----------+
                    |
             Pandas executor
                    |
              JSON response
```

## Backend API

The FastAPI application is in `ExpenseLogger/app/api.py`.

| Endpoint | Method | Purpose |
|---|---|---|
| `/health` | GET | Health status and rows currently loaded |
| `/sync` | POST | Load a transaction batch into backend memory |
| `/sync-categories` | POST | Register category names |
| `/query` | GET | Process a natural-language query |

The current API expects an `X-API-Key` header on the sync and query endpoints. **Do not deploy the current prototype with its development defaults or real financial data.** Security, persistence and user isolation are planned engineering improvements.

## NLP pipeline

1. **Intent matching:** keyword rules are checked and Sentence-BERT template similarity is used as a fallback.
2. **Entity extraction:** merchant aliases, registered merchants and categories are matched using exact and fuzzy matching.
3. **Date parsing:** deterministic patterns handle common relative and calendar date expressions, with `dateparser` as a fallback.
4. **Execution:** Pandas filters the loaded transaction DataFrame and computes the requested result.

The intent templates are stored in `ExpenseLogger/data/intent_templates.json`.

## Reported evaluation

The original project README reports the following results on a synthetic dataset of 423 transactions and 100 labelled natural-language queries:

| Metric | Reported result |
|---|---:|
| Intent classification macro F1 | 0.93 |
| Entity extraction micro F1 | 0.91 |
| Date parsing accuracy | 97.5% |
| Average end-to-end latency | 1.82 s |
| Throughput | 5.1 requests/s |

These are **project-reported figures**, not independently verified benchmark results. Evaluation scripts, dataset details and reproducibility notes will be added as part of the portfolio work.

## Backend quick start

Requirements: Python 3.11 recommended.

```bash
cd ExpenseLogger
python -m venv .venv
```

Activate the environment:

```bash
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
.venv\\Scripts\\Activate.ps1
```

Install dependencies and start the API:

```bash
pip install -r requirements.txt
uvicorn app.api:app --reload
```

The first startup may download the Sentence-Transformers model. The current implementation uses a development API-key fallback; do not expose this local prototype publicly. API configuration and safer startup behaviour are scheduled for the next engineering phase.

## Project structure

```text
AlphaQuery/
├── README.md
├── docs/
│   └── architecture.md
└── ExpenseLogger/
    ├── app/
    │   └── api.py
    ├── core/
    │   ├── intent_matcher.py
    │   ├── entity_extractor.py
    │   ├── date_parser.py
    │   └── executor.py
    ├── data/
    │   └── intent_templates.json
    ├── Dockerfile
    └── requirements.txt
```

## Original team and academic attribution

This project was developed as a final-year engineering project at NMIT, Bengaluru, during academic year 2025–26.

| Contributor | Institution identifier |
|---|---|
| Abhinav Narayan | 1NT22CS008 |
| Akshaye Aaron Azariah | 1NT22CS021 |
| Atharv Bhale | 1NT22CS042 |
| Surya Praveen | 1NT22CS200 |

**Project guide:** Dr. Sujata Joshi, Professor, Department of CSE  
**Institution:** Nitte Meenakshi Institute of Technology, Bengaluru

This fork does not claim sole authorship of the original project. New work in this fork will be identified in its commit history and [contribution notes](CONTRIBUTIONS.md).

## Licence and use

The original project documentation states that this is an academic final-year project under VTU and is **not licensed for commercial use**. No separate `LICENSE` file was present in the inspected repository snapshot. Retain the original restrictions and obtain permission from the relevant rights holders before redistribution or any commercial use. This portfolio fork does not grant additional rights.

## Portfolio development

Planned work includes reproducible backend setup, automated tests, safer configuration, persistent storage, user-level data isolation and a reproducible NLP evaluation process. Planned work is not represented as already implemented.

See [CONTRIBUTIONS.md](CONTRIBUTIONS.md) for the distinction between inherited project work and changes made in this fork.
