import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI

import db
import jobs

import errors
from routes import alerts, assessments, auth, incidents, plans, review, students

def _fail_stuck():
    with db.SessionLocal() as s:
        jobs.fail_stuck(s, datetime.now(timezone.utc))


@asynccontextmanager
async def lifespan(app: FastAPI):
    tasks = [asyncio.create_task(jobs.every(60, _fail_stuck))]
    yield
    for t in tasks:
        t.cancel()


app = FastAPI(title="records", version="0.1.0", lifespan=lifespan)
errors.install(app)
for r in (auth, incidents, students, alerts, plans, assessments, review):
    app.include_router(r.router)


@app.get("/health")
def health():
    return {"status": "ok"}
