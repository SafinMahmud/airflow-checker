# Airflow revision checker

**Live demo: https://airflow-checker.vercel.app**
(Free hosting: if nobody has used it recently, the first load takes about a minute.)

Reads room ventilation schedules from Excel and answers, for every room: does it get enough
outdoor air, what changed since the last revision, and can the answer be trusted?
**All building data here is synthetic. Not for design use.**

To try it: press Fail, search for room 1015 and click it. The panel explains why that room is short of air.

## Run it

Needs Python 3.11+, Node 22+ and Docker.

    docker compose up -d db
    cd backend
    python3 -m venv .venv && source .venv/bin/activate
    pip install -e ".[dev]"
    python -m airflow.cli generate ../data
    python -m airflow.cli load ../data
    ALLOW_SAVING=true uvicorn airflow.api:app --reload

In a second terminal:

    cd frontend
    npm install
    npm run dev                             # then open http://localhost:5173

The API can be tried on its own at http://localhost:8000/docs.

## Test it

    python -m pytest                        # skips the database tests
    docker compose exec db createdb -U airflow airflow_test
    TEST_DATABASE_URL=postgresql://airflow:airflow@localhost:5433/airflow_test python -m pytest
    cd ../frontend && npm test

## Files to try

`samples/rev_11.xlsx` is the next revision of the sample building. Upload it on the "Check a file" screen.

## Useful commands

    python -m airflow.cli room ../data/rev_02.xlsx 1001     # explain one room
    python -m airflow.cli score ../data none                # judge each file alone
    python -m airflow.cli score ../data past                # use earlier revisions too
    python -m airflow.cli score ../data full                # use all revisions

The ventilation rates in `backend/airflow/config/rates.json` still need checking against the standard.
