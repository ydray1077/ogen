from conftest import AGENT


def search(client, query, types, k=8):
    return client.post("/search", json={"query": query, "types": types, "k": k}, headers=AGENT)


def test_search_filters_by_type_and_general(client):
    r = search(client, "תלמיד אמר שהוא רוצה למות", ["self_harm_concern"])
    assert r.status_code == 200
    hits = r.json()
    assert hits
    for h in hits:
        assert "self_harm_concern" in h["tags"] or "general" in h["tags"]


def test_search_ranks_by_similarity(client):
    hits = search(client, "חשש לאובדנות, פסיכולוג", ["self_harm_concern", "violence"]).json()
    assert hits[0]["circular_number"] == "222"
    assert "אובדנות" in hits[0]["text"]
    assert hits == sorted(hits, key=lambda h: -h["score"])


def test_search_result_shape(client):
    h = search(client, "אלימות", ["violence"]).json()[0]
    assert set(h) == {"chunk_id", "collection", "circular_number", "circular_title", "publisher", "section",
                      "section_title", "text", "tags", "score", "effective_date"}
    assert h["circular_title"] == "חוזר בדוי ראשון על אלימות"
    assert h["effective_date"] == "2023-05-28"


def test_search_k_limits(client):
    assert len(search(client, "אלימות", ["violence"], k=1).json()) == 1


def test_search_validation_422(client):
    assert search(client, "", ["violence"]).status_code == 422
    assert search(client, "x", []).status_code == 422
    assert search(client, "x", ["violence"], k=50).status_code == 422
    assert client.post("/search", json={"query": "x"}, headers=AGENT).json()["error"]["code"] == "VALIDATION"


def test_get_chunks_by_ids(client):
    ids = [h["chunk_id"] for h in search(client, "אלימות", ["violence"], k=2).json()]
    got = client.get(f"/chunks?ids={','.join(map(str, ids))}", headers=AGENT).json()
    assert sorted(c["chunk_id"] for c in got) == sorted(ids)
    assert "score" not in got[0]


def test_missing_service_token_401(client):
    r = client.post("/search", json={"query": "x", "types": ["violence"]})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHENTICATED"


def test_coverage_counts_chunks_per_type(client):
    r = client.get("/coverage?types=violence,self_harm_concern,threat", headers=AGENT)
    assert r.status_code == 200
    cov = r.json()
    assert cov["violence"] > 0 and cov["self_harm_concern"] > 0 and cov["threat"] == 0
