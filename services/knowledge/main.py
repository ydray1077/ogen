from contextlib import asynccontextmanager

import base64
import binascii

from fastapi import Depends, FastAPI, Query, Request, Response
from typing import Literal

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

import db
import errors
import models
import regulations
import sections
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
    types: list[str] = []
    k: int = Field(default=8, ge=1, le=20)
    collection: Literal["circulars", "psychology", "regulations"] = "circulars"

    @model_validator(mode="after")
    def _types_for_circulars(self):
        if self.collection == "circulars" and not self.types:
            raise ValueError("searching circulars needs at least one incident type")
        return self


class ChunkOut(BaseModel):
    chunk_id: int
    collection: str
    circular_number: str
    circular_title: str
    publisher: str
    section: str
    section_title: str
    text: str
    tags: list[str]
    effective_date: str | None = None   # circulars: the date in force from (ISO); the newer wins a conflict


class Hit(ChunkOut):
    score: float


def _out(row: models.ChunkRow, src: models.CircularRow) -> dict:
    return dict(chunk_id=row.id, collection=row.collection, circular_number=row.circular_number,
                circular_title=src.title, publisher=src.publisher, section=row.section,
                section_title=row.section_title, text=row.text, tags=row.tags,
                effective_date=src.effective_date.isoformat() if src.effective_date else None)


QUERY_CACHE_SIZE = 512


def embed_query(request: Request, emb, query: str) -> list[float]:
    """Query vectors are cached: rebuilding a plan asks the same questions again."""
    cache = request.app.state.__dict__.setdefault("query_cache", {})
    key = (id(emb), query)
    if key not in cache:
        if len(cache) >= QUERY_CACHE_SIZE:
            cache.pop(next(iter(cache)))
        [cache[key]] = emb.embed([query], "query")
    return cache[key]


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
def search(body: SearchIn, request: Request, _: str = Depends(service),
           session: Session = Depends(db.get_session), emb=Depends(embedder)):
    try:
        q = embed_query(request, emb, body.query)
    except Exception as e:  # Bedrock down or throttled
        raise ApiError(503, "EMBEDDINGS_UNAVAILABLE", "Embedding service did not answer") from e
    C, K = models.ChunkRow, models.CircularRow
    dist = C.embedding.cosine_distance(q).label("dist")
    base = (select(C, K, dist).join(K, K.number == C.circular_number).where(C.collection == body.collection)
            .order_by(dist).limit(body.k))
    if body.collection in ("psychology", "regulations"):
        return [Hit(**_out(c, src), score=round(1 - d, 4)) for c, src, d in session.execute(base).all()]
    typed = session.execute(base.where(C.tags.overlap(list(body.types)))).all()
    general = session.execute(base.where(C.tags.overlap(["general"]), ~C.tags.overlap(list(body.types)))).all()
    hits = [(Hit(**_out(c, src), score=round(1 - d, 4)), 1 - d) for c, src, d in typed + general]
    n_typed = len(typed)
    return [h for h, _ in blend(hits[:n_typed], hits[n_typed:], body.k)]


@app.get("/coverage", response_model=dict[str, int])
def coverage(types: str = Query(pattern=r"^[a-z_]+(,[a-z_]+)*$"), _: str = Depends(service),
             session: Session = Depends(db.get_session)):
    """How many chunks are tagged with each type — 0 means the circulars say nothing about it."""
    from sqlalchemy import func

    C = models.ChunkRow
    return {t: session.scalar(select(func.count()).select_from(C).where(C.collection == "circulars", C.tags.any(t)))
            for t in types.split(",")}


@app.get("/chunks", response_model=list[ChunkOut])
def chunks(ids: str = Query(pattern=r"^\d+(,\d+)*$"), _: str = Depends(service),
           session: Session = Depends(db.get_session)):
    wanted = [int(x) for x in ids.split(",")]
    C, K = models.ChunkRow, models.CircularRow
    rows = session.execute(select(C, K).join(K, K.number == C.circular_number).where(C.id.in_(wanted))).all()
    return [ChunkOut(**_out(c, src)) for c, src in rows]


class SectionOut(BaseModel):
    """One section of a circular. `section_id` is its first chunk's id; it changes when the circular is loaded again."""
    section_id: int
    circular_number: str
    circular_title: str
    effective_date: str | None = None
    chapter: str                             # the title of the chapter it belongs to, "" when there is none
    section: str
    section_title: str
    chars: int
    chunks: list[ChunkOut] | None = None     # only when sections are asked for by id


@app.get("/sections", response_model=list[SectionOut], response_model_exclude_none=True)
def get_sections(ids: str | None = Query(default=None, pattern=r"^\d+(,\d+)*$"), _: str = Depends(service),
                 session: Session = Depends(db.get_session)):
    """Without ids: the table of contents of all the circulars. With ids: those sections whole, in the order asked."""
    def out(s: dict, whole: bool) -> SectionOut:
        first, src = s["chunks"][0], s["circular"]
        return SectionOut(section_id=s["id"], circular_number=src.number, circular_title=src.title,
                          effective_date=src.effective_date.isoformat() if src.effective_date else None,
                          chapter=s["chapter"], section=first.section, section_title=first.section_title,
                          chars=sum(len(c.text) for c in s["chunks"]),
                          chunks=[ChunkOut(**_out(c, src)) for c in s["chunks"]] if whole else None)
    found = sections.read(session)
    if ids is None:
        return [out(s, False) for s in found]
    by_id = {s["id"]: s for s in found}
    return [out(by_id[i], True) for i in dict.fromkeys(int(x) for x in ids.split(",")) if i in by_id]


def reader(request: Request):
    if getattr(request.app.state, "reader", None) is None:
        import bedrock

        request.app.state.reader = regulations.ClaudeReader(
            bedrock.runtime_client(settings().aws_region, read_timeout=120))  # a dense page takes a while
    return request.app.state.reader


class RegulationsIn(BaseModel):
    filename: str = Field(min_length=1, max_length=200)
    content_b64: str = Field(min_length=1)


class RegulationsOut(BaseModel):
    filename: str
    uploaded_at: str
    chars: int
    mode: Literal["full", "search"]
    text: str
    sections: list[ChunkOut] | None = None


def _meta(session: Session) -> models.RegulationMeta:
    meta = session.get(models.RegulationMeta, 1)
    if not meta:
        raise ApiError(404, "NO_REGULATIONS", "The school has not uploaded regulations")
    return meta


@app.get("/regulations", response_model=RegulationsOut, response_model_exclude_none=True)
def get_regulations(sections: bool = False, _: str = Depends(service), session: Session = Depends(db.get_session)):
    meta = _meta(session)
    out = RegulationsOut(**regulations.info(meta))
    if sections:
        C, K = models.ChunkRow, models.CircularRow
        rows = session.execute(select(C, K).join(K, K.number == C.circular_number)
                               .where(C.circular_number == regulations.NUMBER).order_by(C.ordinal)).all()
        out.sections = [ChunkOut(**_out(c, src)) for c, src in rows]
    return out


@app.put("/regulations", response_model=RegulationsOut)
def put_regulations(body: RegulationsIn, _: str = Depends(service), session: Session = Depends(db.get_session),
                    emb=Depends(embedder), rd=Depends(reader)):
    try:
        data = base64.b64decode(body.content_b64, validate=True)
    except (binascii.Error, ValueError) as e:
        raise ApiError(422, "VALIDATION", "content_b64 is not base64") from e
    if len(data) > regulations.MAX_BYTES:
        raise ApiError(413, "FILE_TOO_LARGE", "The file is larger than 10 MB", {"bytes": len(data)})
    try:
        text = regulations.extract(body.filename, data, rd)
    except ApiError:
        raise
    except Exception as e:  # Bedrock down or throttled while reading an image
        raise ApiError(503, "READER_UNAVAILABLE", "The text reader did not answer") from e
    meta = regulations.store(session, body.filename, text, emb)
    return RegulationsOut(**{k: v for k, v in meta.items() if k != "sections"})


@app.delete("/regulations", status_code=204)
def delete_regulations(_: str = Depends(service), session: Session = Depends(db.get_session)):
    if not regulations.remove(session):
        raise ApiError(404, "NO_REGULATIONS", "The school has not uploaded regulations")
    session.commit()
    return Response(status_code=204)
