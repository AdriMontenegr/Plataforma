def _mk_course(client, teacher_id):
    r = client.post("/courses/", json={"title":"C","description":"D","teacher_id":teacher_id})
    cid = r.get_json()["id"]; client.post(f"/courses/{cid}/publish")
    return cid

def test_assessment_flow(client, teacher_id, student_id):
    cid = _mk_course(client, teacher_id)
    r = client.post("/assessments/", json={"title":"Quiz 1","course_id":cid,"max_attempts":2,"policy":"best"})
    aid = r.get_json()["id"]
    client.post(f"/assessments/{aid}/questions", json={"text":"2+2=?","kind":"mc"})
    a = client.get(f"/assessments/{aid}").get_json()
    qid = a["questions"][0]["id"]
    client.post(f"/assessments/questions/{qid}/options", json={"text":"4","correct":True})
    client.post(f"/assessments/questions/{qid}/options", json={"text":"3","correct":False})
    client.post(f"/assessments/{aid}/publish")
    a2 = client.get(f"/assessments/{aid}").get_json()
    correct_opt = [o["id"] for o in a2["questions"][0]["options"] if o["correct"]][0]
    at = client.post(f"/assessments/{aid}/attempts",
                     json={"student_id": student_id, "responses": {str(qid): [correct_opt]}})
    assert at.status_code == 201 and at.get_json()["score"] in (100, 100.0)

def test_assessment_max_attempts(client, teacher_id, student_id):
    cid = _mk_course(client, teacher_id)
    r = client.post("/assessments/", json={"title":"Quiz 2","course_id":cid,"max_attempts":1})
    aid = r.get_json()["id"]; client.post(f"/assessments/{aid}/publish")
    at1 = client.post(f"/assessments/{aid}/attempts", json={"student_id": student_id, "responses": {}})
    assert at1.status_code == 201
    at2 = client.post(f"/assessments/{aid}/attempts", json={"student_id": student_id, "responses": {}})
    assert at2.status_code == 409
