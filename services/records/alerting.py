import models


def add(session, **fields) -> models.Alert:
    """Every new alert goes through here, so the request can send one notice per alert kind after commit."""
    alert = models.Alert(**fields)
    session.add(alert)
    session.info.setdefault("alert_kinds", set()).add(fields["kind"])
    return alert
