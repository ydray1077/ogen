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


GENERAL_CAP = 2


def blend(typed: list, general: list, k: int, general_cap: int = GENERAL_CAP) -> list:
    """Up to k (item, score) pairs: chunks tagged for the incident types first, at most `general_cap`
    general chunks unless there are too few typed ones, all sorted by score."""
    n_general = min(len(general), max(general_cap, k - len(typed)))
    picked = typed[:k - n_general] + general[:n_general]
    if len(picked) < k:
        picked += typed[k - n_general:][:k - len(picked)]
    return sorted(picked, key=lambda x: -x[1])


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
    base = select(C, K.title, dist).join(K, K.number == C.circular_number).order_by(dist).limit(body.k)
    typed = session.execute(base.where(C.tags.overlap(list(body.types)))).all()
    general = session.execute(base.where(C.tags.overlap(["general"]), ~C.tags.overlap(list(body.types)))).all()
    hits = [(Hit(**_out(c, title), score=round(1 - d, 4)), 1 - d) for c, title, d in typed + general]
    n_typed = len(typed)
    return [h for h, _ in blend(hits[:n_typed], hits[n_typed:], body.k)]


@app.get("/coverage", response_model=dict[str, int])
def coverage(types: str = Query(pattern=r"^[a-z_]+(,[a-z_]+)*$"), _: str = Depends(service),
             session: Session = Depends(db.get_session)):
    """How many chunks are tagged with each type — 0 means the circulars say nothing about it."""
    from sqlalchemy import func

    C = models.ChunkRow
    return {t: session.scalar(select(func.count()).select_from(C).where(C.tags.any(t))) for t in types.split(",")}


@app.get("/chunks", response_model=list[ChunkOut])
def chunks(ids: str = Query(pattern=r"^\d+(,\d+)*$"), _: str = Depends(service),
           session: Session = Depends(db.get_session)):
    wanted = [int(x) for x in ids.split(",")]
    C, K = models.ChunkRow, models.CircularRow
    rows = session.execute(select(C, K.title).join(K, K.number == C.circular_number).where(C.id.in_(wanted))).all()
    return [ChunkOut(**_out(c, title)) for c, title in rows]
