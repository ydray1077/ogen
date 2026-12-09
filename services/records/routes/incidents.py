from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

import incidents
import notify
from auth import Actor, actor
from db import get_session
from incidents import IncidentIn, IncidentOut

router = APIRouter()


@router.post("/incidents", response_model=IncidentOut, status_code=201)
def create_incident(body: IncidentIn, request: Request, a: Actor = Depends(actor),
                    session: Session = Depends(get_session)):
    out = incidents.create(session, a, body)
    notify.after_commit(session, notify.from_request(request))
    return out


@router.put("/incidents/{incident_id}", response_model=IncidentOut)
def edit_incident(incident_id: int, body: IncidentIn, request: Request, a: Actor = Depends(actor),
                  session: Session = Depends(get_session)):
    out = incidents.edit(session, a, incident_id, body)
    notify.after_commit(session, notify.from_request(request))
    return out
