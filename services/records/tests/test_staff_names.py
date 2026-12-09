from conftest import COORDINATOR, SERVICE, as_staff


def test_staff_names_lists_active_staff(client):
    r = client.get("/staff/names", headers=as_staff(COORDINATOR))
    assert r.status_code == 200
    names = r.json()
    assert "נועה ברק" in names and "רונית לוי" in names and len(names) == 5


def test_staff_names_needs_identity(client):
    assert client.get("/staff/names", headers=SERVICE).status_code == 401
