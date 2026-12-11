from fastapi import Depends, FastAPI, Request
from pydantic import BaseModel, Field

import errors
import plan_graph
import roles_suggest
import tracing
from clients import KnowledgeClient, RecordsClient
from config import settings
from errors import ApiError

app = FastAPI(title="agent", version="0.1.0")
errors.install(app)


class PlanRequest(BaseModel):
    student_id: int


def caller(request: Request) -> int:
    if not settings().tokens.get(request.headers.get("X-Service-Token", "")):
        raise ApiError(401, "UNAUTHENTICATED", "Missing or unknown service token")
    raw = request.headers.get("X-Staff-Id", "")
    if not (raw.isascii() and raw.isdigit()):
        raise ApiError(401, "UNAUTHENTICATED", "Missing staff id")
    return int(raw)


def get_llm(request: Request):
    if getattr(request.app.state, "llm", None) is None:
        from llm import make_llm

        request.app.state.llm = make_llm(settings().plan_model, settings().aws_region)
    return request.app.state.llm


def get_suggest_llm(request: Request):
    if getattr(request.app.state, "suggest_llm", None) is None:
        from llm import make_llm

        request.app.state.suggest_llm = make_llm(settings().suggest_model, settings().aws_region,
                                                 max_tokens=300, read_timeout=10, attempts=1)
    return request.app.state.suggest_llm


class SuggestStudent(BaseModel):
    id: int
    name: str = Field(max_length=200)
    gender: str | None = None


class SuggestIn(BaseModel):
    description: str = Field(max_length=5000)
    students: list[SuggestStudent] = Field(max_length=30)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/plans", status_code=201)
def build_plan(body: PlanRequest, staff_id: int = Depends(caller), llm=Depends(get_llm)):
    s = settings()
    records = RecordsClient(s.records_url, s.records_token, staff_id)
    if "plan.create" not in records.me()["permissions"]:
        raise ApiError(403, "FORBIDDEN", "Missing permission", {"permission": "plan.create"})
    knowledge = KnowledgeClient(s.knowledge_url, s.knowledge_token)
    graph = plan_graph.build(llm, records, knowledge, model_name=s.plan_model, callbacks=tracing.callbacks())
    return plan_graph.run(graph, body.student_id)


@app.post("/roles/suggest")
def suggest_roles(body: SuggestIn, staff_id: int = Depends(caller), llm=Depends(get_suggest_llm)):
    """Optional help for the incident form; saves nothing. If staff names or the student list cannot be fetched,
    the text cannot be cleaned, so no model call is made."""
    s = settings()
    records = RecordsClient(s.records_url, s.records_token, staff_id)
    try:
        staff, roster = records.staff_names(), records.students()
    except ApiError:
        return {"roles": {}}
    roles = roles_suggest.suggest(llm, body.description, [x.model_dump() for x in body.students], staff,
                                  callbacks=tracing.callbacks(), roster=roster)
    return {"roles": {str(k): v for k, v in roles.items()}}
