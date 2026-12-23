# Airflow revision checker

Reads room ventilation schedules from Excel and answers, for every room: does it get enough
outdoor air, and can that answer be trusted? **All building data here is synthetic. Not for design use.**

Status: stages 1 and 2 of 5 (calculation, Excel import). Database, API and interface come next.

    cd backend
    python -m venv .venv && source .venv/bin/activate
    pip install -e ".[dev]"
    python -m pytest
    python -m airflow.cli generate ../data
    python -m airflow.cli score ../data
    python -m airflow.cli room ../data/rev_02.xlsx 1001

The ventilation rates in `backend/airflow/config/rates.json` still need checking against the standard.
