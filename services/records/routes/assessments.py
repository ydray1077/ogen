from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

import assessments
import notify
from assessments import ResultIn
from auth import Actor, require
from db import get_session

router = APIRouter()


@router.put("/assessments/{assessment_id}/result")
def put_result(assessment_id: int, body: ResultIn, request: Request,
               _: Actor = Depends(require("assessment.write")), session: Session = Depends(get_session)):
    out = assessments.write_result(session, assessment_id, body)
    notify.after_commit(session, notify.from_request(request))
    return out
