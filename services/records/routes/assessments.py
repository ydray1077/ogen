from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

import assessments
from assessments import ResultIn
from auth import Actor, require
from db import get_session

router = APIRouter()


@router.put("/assessments/{assessment_id}/result")
def put_result(assessment_id: int, body: ResultIn, _: Actor = Depends(require("assessment.write")),
               session: Session = Depends(get_session)):
    return assessments.write_result(session, assessment_id, body)
