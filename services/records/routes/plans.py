from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import models
from auth import Actor, require
from db import get_session
from errors import ApiError

router = APIRouter()


class Entry(BaseModel):
    date: str
    kind: Literal["incident", "session"]
    types: list[str] = []


class PlanLine(BaseModel):
    kind: Literal["must", "must_not", "recommended", "draft", "school"]
    text: str = Field(min_length=1)
    chunk_id: int
    circular_number: str
    circular_title: str
    section: str
    section_title: str
    quote: str = Field(min_length=1)
    entry: Entry | None = None
    hat: Literal["authoritative", "responsible", "therapeutic"] | None = None
    # must / must_not: when the step is due. The lines come in the order to do them; older plans have no time.
    when: Literal["now", "today", "days", "later"] | None = None
    collection: Literal["circulars", "psychology", "regulations"] = "circulars"
    publisher: str = ""
    effective_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    # [start, end] spans of the quote the line is based on, shown in yellow in the circular
    highlights: list[list[int]] = Field(default=[], max_length=3)

    @model_validator(mode="after")
    def _spans_inside_quote(self):
        for span in self.highlights:
            if len(span) != 2 or not 0 <= span[0] < span[1] <= len(self.quote):
                raise ValueError("each highlight is [start, end] inside the quote")
        return self


class Source(BaseModel):
    chunk_id: int
    quote: str
    circular_number: str
    circular_title: str
    section: str
    section_title: str
    collection: Literal["circulars", "psychology", "regulations"] = "circulars"
    publisher: str = ""
    effective_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


def _check_spans(quote: str, highlights: list[list[int]]) -> None:
    for span in highlights:
        if len(span) != 2 or not 0 <= span[0] < span[1] <= len(quote):
            raise ValueError("each highlight is [start, end] inside the quote")


class ConflictSide(BaseModel):
    chunk_id: int
    quote: str = Field(min_length=1)
    section: str = ""
    section_title: str = ""
    circular_number: str = ""
    circular_title: str = ""
    effective_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    highlights: list[list[int]] = Field(default=[], max_length=3)

    @model_validator(mode="after")
    def _spans_inside_quote(self):
        _check_spans(self.quote, self.highlights)
        return self


class SchoolConflict(BaseModel):
    """The school regulations say something a circular contradicts. The plan followed the circular."""
    note: str = Field(min_length=1, max_length=400)
    school: ConflictSide
    circular: ConflictSide


class Recommendation(BaseModel):
    """The therapist's summary: one block of at most 4 lines, in one or more tones."""
    text: str = Field(min_length=1, max_length=600)
    hats: list[Literal["authoritative", "responsible", "therapeutic"]] = []
    sources: list[Source] = []

    @field_validator("text")
    @classmethod
    def _four_lines(cls, v: str) -> str:
        if v.strip().count("\n") >= 4:
            raise ValueError("at most 4 lines")
        return v.strip()


class PlanIn(BaseModel):
    lines: list[PlanLine]
    recommendation: Recommendation | None = None
    removed_lines: int = Field(ge=0)
    not_found_types: list[str] = []
    school_conflicts: list[SchoolConflict] = Field(default=[], max_length=10)
    skill_version: str
    model: str


class PlanOut(PlanIn):
    id: int
    student_id: int
    version: int
    created_by: int
    created_at: datetime


def _student(session: Session, student_id: int) -> models.Student:
    s = session.get(models.Student, student_id)
    if not s:
        raise ApiError(404, "STUDENT_NOT_FOUND", "Unknown student", {"student_ids": [student_id]})
    return s


@router.post("/students/{student_id}/plans", response_model=PlanOut, status_code=201)
def create_plan(student_id: int, body: PlanIn, a: Actor = Depends(require("plan.create")),
                session: Session = Depends(get_session)):
    _student(session, student_id)
    session.execute(select(models.Student.id).where(models.Student.id == student_id).with_for_update())
    version = (session.scalar(select(func.max(models.Plan.version)).where(models.Plan.student_id == student_id))
               or 0) + 1
    p = models.Plan(student_id=student_id, version=version, lines=[x.model_dump() for x in body.lines],
                    recommendation=body.recommendation.model_dump() if body.recommendation else None,
                    removed_lines=body.removed_lines, not_found_types=body.not_found_types,
                    school_conflicts=[c.model_dump() for c in body.school_conflicts],
                    skill_version=body.skill_version, model=body.model, created_by=a.staff_id)
    session.add(p)
    session.add(models.AccessLog(staff_id=a.staff_id, service=a.service, student_id=student_id,
                                 action="create_plan"))
    session.commit()
    return PlanOut.model_validate(p, from_attributes=True)


@router.get("/students/{student_id}/plans/latest", response_model=PlanOut)
def latest_plan(student_id: int, _: Actor = Depends(require("student.view")),
                session: Session = Depends(get_session)):
    _student(session, student_id)
    p = session.scalar(select(models.Plan).where(models.Plan.student_id == student_id)
                       .order_by(models.Plan.version.desc()).limit(1))
    if not p:
        raise ApiError(404, "PLAN_NOT_FOUND", "No plan for this student yet")
    return PlanOut.model_validate(p, from_attributes=True)
