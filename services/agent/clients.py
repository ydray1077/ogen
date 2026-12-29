"""The agent's tools: HTTP clients for records and knowledge. 5 s timeout, one retry on network errors and 5xx."""
import httpx

from errors import ApiError

TIMEOUT = 5.0


def _call(method: str, url: str, headers: dict, unavailable: str, **kw) -> httpx.Response:
    last: Exception | None = None
    for _ in range(2):
        try:
            r = httpx.request(method, url, headers=headers, timeout=TIMEOUT, **kw)
        except httpx.TransportError as e:
            last = e
            continue
        if r.status_code >= 500:
            last = RuntimeError(f"{r.status_code}")
            continue
        return r
    raise ApiError(503, unavailable, f"{unavailable.split('_')[0].lower()} did not answer") from last


def _raise_for(r: httpx.Response) -> None:
    if r.is_success:
        return
    try:
        e = r.json()["error"]
    except (ValueError, KeyError, TypeError):
        e = {"code": "UPSTREAM_ERROR", "message": r.text[:200], "details": {}}
    raise ApiError(r.status_code, e.get("code", "UPSTREAM_ERROR"), e.get("message", ""), e.get("details") or {})


class RecordsClient:
    """With a staff id, the agent acts for that staff member (plans). Without one, it acts as the agent service
    itself (the risk worker), with the small fixed permissions records gives it."""

    def __init__(self, base: str, token: str, staff_id: int | None = None):
        self.base = base.rstrip("/")
        self.headers = {"X-Service-Token": token}
        if staff_id is not None:
            self.headers["X-Staff-Id"] = str(staff_id)

    def _req(self, method: str, path: str, **kw):
        r = _call(method, f"{self.base}{path}", self.headers, "RECORDS_UNAVAILABLE", **kw)
        _raise_for(r)
        return r.json()

    def me(self) -> dict:
        return self._req("GET", "/me")

    def file(self, student_id: int) -> dict:
        return self._req("GET", f"/students/{student_id}/file")

    def students(self) -> list[dict]:
        return self._req("GET", "/students")

    def staff_names(self) -> list[str]:
        return self._req("GET", "/staff/names")

    def put_result(self, assessment_id: int, result: dict) -> dict:
        return self._req("PUT", f"/assessments/{assessment_id}/result", json=result)

    def save_plan(self, student_id: int, plan: dict) -> dict:
        return self._req("POST", f"/students/{student_id}/plans", json=plan)


class KnowledgeClient:
    def __init__(self, base: str, token: str):
        self.base = base.rstrip("/")
        self.headers = {"X-Service-Token": token}

    def search(self, query: str, types: list[str], k: int = 8, collection: str = "circulars") -> list[dict]:
        r = _call("POST", f"{self.base}/search", self.headers, "KNOWLEDGE_UNAVAILABLE",
                  json={"query": query, "types": types, "k": k, "collection": collection})
        _raise_for(r)
        return r.json()

    def sections(self, ids: list[int] | None = None) -> list[dict]:
        """The circulars' table of contents; with ids, those sections whole (each with its chunks), in that order."""
        r = _call("GET", f"{self.base}/sections", self.headers, "KNOWLEDGE_UNAVAILABLE",
                  params={"ids": ",".join(map(str, ids))} if ids else {})
        _raise_for(r)
        return r.json()

    def regulations(self) -> dict | None:
        """The school regulations with all their sections, or None if the school did not upload any."""
        r = _call("GET", f"{self.base}/regulations", self.headers, "KNOWLEDGE_UNAVAILABLE", params={"sections": "true"})
        if r.status_code == 404:
            return None
        _raise_for(r)
        return r.json()

    def coverage(self, types: list[str]) -> dict[str, int]:
        r = _call("GET", f"{self.base}/coverage", self.headers, "KNOWLEDGE_UNAVAILABLE",
                  params={"types": ",".join(types)})
        _raise_for(r)
        return r.json()
