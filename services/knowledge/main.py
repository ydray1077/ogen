from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

import db
import errors
import models
from config import settings
from errors import ApiError


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_schema()
    yield


app = FastAPI(title="knowledge", version="0.1.0", lifespan=lifespan)
errors.install(app)


def embedder(request: Request):
    if getattr(request.app.state, "embedder", None) is None:
        import bedrock

        request.app.state.embedder = bedrock.CohereEmbedder(bedrock.runtime_client(settings().aws_region))
    return request.app.state.embedder


def service(request: Request) -> str:
    name = settings().tokens.get(request.headers.get("X-Service-Token", ""))
    if not name:
        raise ApiError(401, "UNAUTHENTICATED", "Missing or unknown service token")
    return name


class SearchIn(BaseModel):
    query: str = Field(min_length=1)
    types: list[str] = Field(min_length=1)
    k: int = Field(default=8, ge=1, le=20)


class ChunkOut(BaseModel):
    chunk_id: int
    circular_number: str
    circular_title: str
    section: str
    section_title: str
    text: str
    tags: list[str]


class Hit(ChunkOut):
    score: float


def _out(row: models.ChunkRow, title: str) -> dict:
    return dict(chunk_id=row.id, circular_number=row.circular_number, circular_title=title, section=row.section,
                section_title=row.section_title, text=row.text, tags=row.tags)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/search", response_model=list[Hit])
def search(body: SearchIn, _: str = Depends(service), session: Session = Depends(db.get_session),
           emb=Depends(embedder)):
    try:
        [q] = emb.embed([body.query], "query")
    except Exception as e:  # Bedrock down or throttled
        raise ApiError(503, "EMBEDDINGS_UNAVAILABLE", "Embedding service did not answer") from e
    C, K = models.ChunkRow, models.CircularRow
    dist = C.embedding.cosine_distance(q).label("dist")
    rows = session.execute(
        select(C, K.title, dist).join(K, K.number == C.circular_number)
        .where(C.tags.overlap(list({*body.types, "general"})))
        .order_by(dist).limit(body.k)
    ).all()
    return [Hit(**_out(c, title), score=round(1 - d, 4)) for c, title, d in rows]


@app.get("/chunks", response_model=list[ChunkOut])
def chunks(ids: str = Query(pattern=r"^\d+(,\d+)*$"), _: str = Depends(service),
           session: Session = Depends(db.get_session)):
    wanted = [int(x) for x in ids.split(",")]
    C, K = models.ChunkRow, models.CircularRow
    rows = session.execute(select(C, K.title).join(K, K.number == C.circular_number).where(C.id.in_(wanted))).all()
    return [ChunkOut(**_out(c, title)) for c, title in rows]
