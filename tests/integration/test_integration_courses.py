# tests/integration/test_integration_courses.py

def _mk_course(client, teacher_id, title="Curso Demo Python", desc="Descripcion suficientemente larga para pasar validaciones"):
    r = client.post("/courses/", json={
        "title": title,
        "description": desc,
        "teacher_id": teacher_id
    })
    data = r.get_json()
    assert r.status_code == 201, data  # si falla, imprime el body
    return data["id"]

def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json().get("status") == "ok"

def test_create_and_publish_course(client, teacher_id):
    cid = _mk_course(client, teacher_id)
    r2 = client.post(f"/courses/{cid}/publish")
    assert r2.status_code == 200
    assert r2.get_json()["state"] == "published"

def test_enroll_student_success(client, teacher_id, student_id):
    cid = _mk_course(client, teacher_id, title="Curso Publico", desc="Descripcion larga para inscripcion correcta")
    client.post(f"/courses/{cid}/publish")
    er = client.post(f"/courses/{cid}/enroll", json={"student_id": student_id})
    assert er.status_code == 201, er.get_json()
    assert er.get_json()["status"] == "active"

def test_enroll_duplicate_error(client, teacher_id, student_id):
    cid = _mk_course(client, teacher_id, title="Curso Duplicado", desc="Descripcion valida duplicado")
    client.post(f"/courses/{cid}/publish")
    client.post(f"/courses/{cid}/enroll", json={"student_id": student_id})
    er2 = client.post(f"/courses/{cid}/enroll", json={"student_id": student_id})
    assert er2.status_code == 409, er2.get_json()

def test_material_kind_validation(client, teacher_id):
    cid = _mk_course(client, teacher_id, title="Curso Material", desc="Descripcion valida material")
    r = client.post(f"/courses/{cid}/materials", json={"kind": "ppt", "url": "x"})
    assert r.status_code == 400, r.get_json()
