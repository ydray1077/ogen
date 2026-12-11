"""School profile: the optional school regulations. Stored in the knowledge service; records checks who may act."""
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

import knowledge
from auth import Actor, require

router = APIRouter()


class RegulationsIn(BaseModel):
    filename: str = Field(min_length=1, max_length=200)
    content_b64: str = Field(min_length=1, max_length=14_500_000)  # 10 MB file, base64


class RegulationsOut(BaseModel):
    filename: str
    uploaded_at: str
    chars: int
    mode: str
    text: str


@router.get("/school/regulations", response_model=RegulationsOut)
def get_regulations(_: Actor = Depends(require("student.view")), k=Depends(knowledge.client)):
    return k.get()


@router.put("/school/regulations", response_model=RegulationsOut)
def put_regulations(body: RegulationsIn, _: Actor = Depends(require("school.manage")),
                    k=Depends(knowledge.client)):
    return k.put(body.filename, body.content_b64)


@router.delete("/school/regulations", status_code=204)
def delete_regulations(_: Actor = Depends(require("school.manage")), k=Depends(knowledge.client)):
    k.delete()
    return Response(status_code=204)
