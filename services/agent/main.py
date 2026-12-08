from fastapi import Depends, FastAPI, Request
from pydantic import BaseModel

import errors
import plan_graph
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
