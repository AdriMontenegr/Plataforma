def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json().get("status") == "ok"

def test_create_and_publish_course(client, teacher_id):
    r = client.post("/courses/", json={"title":"Python Basico","description":"Intro","teacher_id":teacher_id})
    assert r.status_code == 201
    cid = r.get_json()["id"]
    r2 = client.post(f"/courses/{cid}/publish")
    assert r2.status_code == 200 and r2.get_json()["state"] == "published"

def test_enroll_student_success(client, teacher_id, student_id):
    cr = client.post("/courses/", json={"title":"Curso Pub","description":"D","teacher_id":teacher_id})
    cid = cr.get_json()["id"]; client.post(f"/courses/{cid}/publish")
    er = client.post(f"/courses/{cid}/enroll", json={"student_id":student_id})
    assert er.status_code == 201 and er.get_json()["status"] == "active"

def test_enroll_duplicate_error(client, teacher_id, student_id):
    cr = client.post("/courses/", json={"title":"Curso Dup","description":"D","teacher_id":teacher_id})
    cid = cr.get_json()["id"]; client.post(f"/courses/{cid}/publish")
    client.post(f"/courses/{cid}/enroll", json={"student_id":student_id})
    er2 = client.post(f"/courses/{cid}/enroll", json={"student_id":student_id})
    assert er2.status_code == 409

def test_material_kind_validation(client, teacher_id):
    cr = client.post("/courses/", json={"title":"Curso Mat","description":"D","teacher_id":teacher_id})
    cid = cr.get_json()["id"]
    r = client.post(f"/courses/{cid}/materials", json={"kind":"ppt","url":"x"})
    assert r.status_code == 400
