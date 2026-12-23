# Airflow revision checker

Reads room ventilation schedules from Excel and answers, for every room: does it get enough
outdoor air, what changed since the last revision, and can the answer be trusted?
**All building data here is synthetic. Not for design use.**

Status: stages 1 to 3 of 5 (calculation, Excel import, database, comparison, API). The interface comes next.

## Run it

Needs Python 3.11+ and Docker.

    docker compose up -d db
    cd backend
    python3 -m venv .venv && source .venv/bin/activate
    pip install -e ".[dev]"
    python -m airflow.cli generate ../data
    python -m airflow.cli load ../data
    uvicorn airflow.api:app --reload        # then open http://localhost:8000/docs

## Test it

    python -m pytest                        # skips the database tests
    docker compose exec db createdb -U airflow airflow_test
    TEST_DATABASE_URL=postgresql://airflow:airflow@localhost:5433/airflow_test python -m pytest

## Useful commands

    python -m airflow.cli room ../data/rev_02.xlsx 1001     # explain one room
    python -m airflow.cli score ../data none                # judge each file alone
    python -m airflow.cli score ../data past                # use earlier revisions too
    python -m airflow.cli score ../data full                # use all revisions

The ventilation rates in `backend/airflow/config/rates.json` still need checking against the standard.
