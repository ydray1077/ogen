from fastapi import FastAPI

import errors
from routes import alerts, auth, incidents, plans, students

app = FastAPI(title="records", version="0.1.0")
errors.install(app)
for r in (auth, incidents, students, alerts, plans):
    app.include_router(r.router)


@app.get("/health")
def health():
    return {"status": "ok"}
