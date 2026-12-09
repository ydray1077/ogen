from typing import Annotated, Literal, Union

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

import models
from auth import Actor, require
from db import get_session
from errors import ApiError
from incidents import IncidentType

router = APIRouter()


class TypeParams(BaseModel):
    type: IncidentType


class CountParams(BaseModel):
    type: IncidentType
    n: int = Field(ge=1, le=50)
    days: int = Field(default=30, ge=1, le=365)


class LevelParams(BaseModel):
    min_level: int = Field(ge=1, le=4)


class TypeRule(BaseModel):
    kind: Literal["type"]
    params: TypeParams


class CountRule(BaseModel):
    kind: Literal["count"]
    params: CountParams


class LevelRule(BaseModel):
    kind: Literal["level"]
    params: LevelParams


RuleIn = Annotated[Union[TypeRule, CountRule, LevelRule], Field(discriminator="kind")]


def _out(r: models.AlertRule) -> dict:
    return {"id": r.id, "kind": r.kind, "params": r.params, "created_at": r.created_at}


@router.get("/alert-rules")
def my_rules(a: Actor = Depends(require("alerts.receive")), session: Session = Depends(get_session)):
    return [_out(r) for r in session.scalars(select(models.AlertRule).where(models.AlertRule.staff_id == a.staff_id)
                                             .order_by(models.AlertRule.id))]


@router.post("/alert-rules", status_code=201)
def add_rule(body: RuleIn, a: Actor = Depends(require("alerts.receive")), session: Session = Depends(get_session)):
    r = models.AlertRule(staff_id=a.staff_id, kind=body.kind, params=body.params.model_dump())
    session.add(r)
    session.commit()
    return _out(r)


@router.delete("/alert-rules/{rule_id}", status_code=204)
def delete_rule(rule_id: int, a: Actor = Depends(require("alerts.receive")), session: Session = Depends(get_session)):
    r = session.get(models.AlertRule, rule_id)
    if not r or r.staff_id != a.staff_id:
        raise ApiError(404, "RULE_NOT_FOUND", "Unknown rule")
    session.delete(r)
    session.commit()
    return Response(status_code=204)
