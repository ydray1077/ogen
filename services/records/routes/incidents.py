from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

import incidents
from auth import Actor, actor, require
from db import get_session
from incidents import IncidentIn, IncidentOut

router = APIRouter()


@router.post("/incidents", response_model=IncidentOut, status_code=201)
def create_incident(body: IncidentIn, a: Actor = Depends(require("incident.create")),
                    session: Session = Depends(get_session)):
    return incidents.create(session, a, body)


@router.put("/incidents/{incident_id}", response_model=IncidentOut)
def edit_incident(incident_id: int, body: IncidentIn, a: Actor = Depends(actor),
                  session: Session = Depends(get_session)):
    return incidents.edit(session, a, incident_id, body)
