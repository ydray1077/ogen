import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI

import db
import jobs
from config import settings

import errors
from routes import alert_members, alert_rules, alerts, assessments, auth, incidents, plans, review, roles, school, steps, students

def _fail_stuck():
    with db.SessionLocal() as s:
        jobs.fail_stuck(s, datetime.now(timezone.utc))


@asynccontextmanager
async def lifespan(app: FastAPI):
    tasks = [asyncio.create_task(jobs.every(60, _fail_stuck))]
    s = settings()
    if s.queue_url:
        import boto3

        import relay

        import notify

        sqs = boto3.client("sqs", region_name=s.aws_region, config=notify.aws_config())

        def _relay():
            with db.SessionLocal() as session:
                relay.run_once(session, sqs, s.queue_url)

        tasks.append(asyncio.create_task(jobs.every(5, _relay)))
    yield
    for t in tasks:
        t.cancel()


app = FastAPI(title="records", version="0.1.0", lifespan=lifespan)
errors.install(app)
for r in (auth, incidents, students, alert_members, alerts, plans, assessments, review, alert_rules, roles, steps, school):
    app.include_router(r.router)


@app.get("/health")
def health():
    return {"status": "ok"}
