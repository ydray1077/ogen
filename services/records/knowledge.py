"""Client for the knowledge service, which holds the school regulations. Errors keep their status and code."""
import httpx

from config import settings
from errors import ApiError

TIMEOUT = 170  # reading a scanned file with Claude can take a while; nginx allows 180 s


class Knowledge:
    def __init__(self, base: str, token: str):
        self.base, self.headers = base.rstrip("/"), {"X-Service-Token": token}

    def _req(self, method: str, path: str, **kw):
        try:
            r = httpx.request(method, f"{self.base}{path}", headers=self.headers, timeout=TIMEOUT, **kw)
        except httpx.HTTPError as e:
            raise ApiError(503, "KNOWLEDGE_UNAVAILABLE", "The knowledge service did not answer") from e
        if r.status_code >= 400:
            try:
                err = r.json()["error"]
            except (ValueError, KeyError, TypeError):
                err = {}
            raise ApiError(r.status_code, err.get("code", "KNOWLEDGE_ERROR"), err.get("message", r.text[:200]),
                           err.get("details") or {})
        return r.json() if r.content else None

    def get(self) -> dict:
        return self._req("GET", "/regulations")

    def put(self, filename: str, content_b64: str) -> dict:
        return self._req("PUT", "/regulations", json={"filename": filename, "content_b64": content_b64})

    def delete(self) -> None:
        self._req("DELETE", "/regulations")


def client() -> Knowledge:
    s = settings()
    if not s.knowledge_url or not s.knowledge_token:
        raise ApiError(503, "KNOWLEDGE_UNAVAILABLE", "The knowledge service is not configured")
    return Knowledge(s.knowledge_url, s.knowledge_token)
