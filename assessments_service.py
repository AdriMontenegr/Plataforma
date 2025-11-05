# assessments_service.py
from typing import Dict, List
from models import db, Assessment, Attempt, Grade
from enums import Policy

def _apply_policy(history: List[float], new_score: float, policy: str) -> float:
    # Re-usa tu implementación si ya existe. Mantengo lógica segura aquí.
    if policy == Policy.LAST.value:
        return new_score
    if policy == Policy.AVG.value:
        vals = history + [new_score]
        return round(sum(vals) / len(vals), 2)
    # default: best
    return max(history + [new_score]) if history else new_score

def _calculate_score(responses: Dict, assessment: Assessment) -> float:
    # Si ya tienes esta función, elimina esta versión y usa la tuya. Esta es estricta set-equality.
    if not assessment.questions:
        return 0.0
    total = len(assessment.questions)
    correct = 0
    for q in assessment.questions:
        expected = {opt.id for opt in q.options if opt.correct}
        got = set(responses.get(str(q.id), []) or responses.get(q.id, []) or [])
        if expected and got == expected:
            correct += 1
    return round(100.0 * correct / total, 2)

def _upsert_grade(student_id: int, course_id: int, value: float) -> None:
    g = Grade.query.filter_by(student_id=student_id, course_id=course_id).first()
    if g is None:
        g = Grade(student_id=student_id, course_id=course_id, value=value)
        db.session.add(g)
    else:
        g.value = value

def submit_attempt_service(assessment: Assessment, student_id: int, responses: Dict) -> float:
    # calcula score y aplica política con historial
    score = _calculate_score(responses, assessment)
    history = [g.value for g in assessment.grades if g.student_id == student_id]
    final = _apply_policy(history, score, assessment.policy)
    # persiste Attempt y Grade
    att = Attempt(assessment_id=assessment.id, student_id=student_id, score=score, finished=True)
    db.session.add(att)
    _upsert_grade(student_id, assessment.course_id, final)
    return final
