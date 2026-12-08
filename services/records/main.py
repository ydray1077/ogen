from fastapi import FastAPI

import errors
from routes import auth

app = FastAPI(title="records", version="0.1.0")
errors.install(app)
app.include_router(auth.router)


@app.get("/health")
def health():
    return {"status": "ok"}
