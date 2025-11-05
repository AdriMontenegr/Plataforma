from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Any, List, Tuple

from flask import Blueprint, request, jsonify
from sqlalchemy.exc import SQLAlchemyError

from models import db, Course, Assessment, Question, Option, Attempt, Grade, User
from schemas import AssessmentCreateSchema

bp_assess = Blueprint("assessments", __name__, url_prefix="/assessments")

# ===========
# Utilidades
# ===========

@dataclass
class ServiceResult:
    ok: bool
    data: Dict[str, Any] | None = None
    error: str | None = None
    status: int = 200


def commit_or_error() -> ServiceResult:
    try:
        db.session.commit()
        return ServiceResult(ok=True)
    except SQLAlchemyError as exc:
        db.session.rollback()
        return ServiceResult(ok=False, error=str(exc), status=500)


def assessment_to_dict(a: Assessment) -> Dict[str, Any]:
    return {
        "id": a.id,
        "title": a.title,
        "course_id": a.course_id,
        "max_attempts": a.max_attempts,
        "policy": a.policy,
        "published": a.published,
        "questions": [
            {
                "id": q.id,
                "text": q.text,
                "kind": q.kind,
                "options": [{"id": o.id, "text": o.text, "correct": o.correct} for o in q.options],
            }
            for q in a.questions
        ],
    }


# ===============
# Endpoints CRUD
# ===============

@bp_assess.post("/")
def create_assessment():
    payload = request.get_json(force=True, silent=True) or {}
    data, errors = None, None
    try:
        data = AssessmentCreateSchema().load(payload)
    except Exception as exc:
        errors = getattr(exc, "messages", {"_error": "invalid payload"})
    if errors:
        return jsonify({"errors": errors}), 400

    course = Course.query.get_or_404(data["course_id"])
    a = Assessment(
        title=data["title"],
        course=course,
        max_attempts=data.get("max_attempts", 1),
        policy=data.get("policy", "best"),
        published=False,
    )
    db.session.add(a)
    res = commit_or_error()
    if not res.ok:
        return jsonify({"error": res.error}), res.status
    return jsonify(assessment_to_dict(a)), 201


@bp_assess.get("/<int:assessment_id>")
def get_assessment(assessment_id: int):
    a = Assessment.query.get_or_404(assessment_id)
    return jsonify(assessment_to_dict(a)), 200


@bp_assess.patch("/<int:assessment_id>")
def update_assessment(assessment_id: int):
    a = Assessment.query.get_or_404(assessment_id)
    data = request.get_json(force=True, silent=True) or {}

    title = data.get("title")
    policy = data.get("policy")
    max_attempts = data.get("max_attempts")

    if title:
        a.title = title
    if policy in {"best", "last", "avg"}:
        a.policy = policy
    if isinstance(max_attempts, int) and 1 <= max_attempts <= 10:
        a.max_attempts = max_attempts

    res = commit_or_error()
    if not res.ok:
        return jsonify({"error": res.error}), res.status
    return jsonify(assessment_to_dict(a)), 200


@bp_assess.delete("/<int:assessment_id>")
def delete_assessment(assessment_id: int):
    a = Assessment.query.get_or_404(assessment_id)
    db.session.delete(a)
    res = commit_or_error()
    if not res.ok:
        return jsonify({"error": res.error}), res.status
    return jsonify({"status": "deleted"}), 200


# ======================
# Preguntas y opciones
# ======================

@bp_assess.post("/<int:assessment_id>/questions")
def add_question(assessment_id: int):
    a = Assessment.query.get_or_404(assessment_id)
    data = request.get_json(force=True, silent=True) or {}
    text = data.get("text")
    kind = data.get("kind")

    if not text or kind not in {"mc", "tf"}:
        return jsonify({"error": "text required and kind must be mc|tf"}), 400

    q = Question(text=text, kind=kind, assessment=a)
    db.session.add(q)
    res = commit_or_error()
    if not res.ok:
        return jsonify({"error": res.error}), res.status
    return jsonify(assessment_to_dict(a)), 201


@bp_assess.post("/questions/<int:question_id>/options")
def add_option(question_id: int):
    q = Question.query.get_or_404(question_id)
    data = request.get_json(force=True, silent=True) or {}
    text = data.get("text")
    correct = bool(data.get("correct", False))
    if not text:
        return jsonify({"error": "text required"}), 400

    o = Option(text=text, correct=correct, question=q)
    db.session.add(o)
    res = commit_or_error()
    if not res.ok:
        return jsonify({"error": res.error}), res.status
    return jsonify(
        {"question_id": q.id, "options": [{"id": x.id, "text": x.text, "correct": x.correct} for x in q.options]}
    ), 201


# ===========
# Publicación
# ===========

@bp_assess.post("/<int:assessment_id>/publish")
def publish_assessment(assessment_id: int):
    a = Assessment.query.get_or_404(assessment_id)
    a.published = True
    res = commit_or_error()
    if not res.ok:
        return jsonify({"error": res.error}), res.status
    return jsonify({"status": "published", "assessment_id": a.id}), 200


# ===========
# Intentos y calificación
# ===========

def _calculate_score(responses: Dict[int, List[int]], assessment: Assessment) -> float:
    """
    Calcula el score simple: % de preguntas correctas.
    responses: {question_id: [option_ids_seleccionadas]}
    """
    if not assessment.questions:
        return 0.0

    correct_count = 0
    for q in assessment.questions:
        selected = set(responses.get(q.id, []))
        correct_set = {o.id for o in q.options if o.correct}
        if selected == correct_set and len(correct_set) > 0:
            correct_count += 1

    return round(100.0 * correct_count / len(assessment.questions), 2)


def _apply_policy(existing_scores: List[float], new_score: float, policy: str) -> float:
    scores = existing_scores + [new_score]
    if policy == "last":
        return new_score
    if policy == "avg":
        return round(sum(scores) / len(scores), 2)
    return max(scores)  # best


@bp_assess.post("/<int:assessment_id>/attempts")
def submit_attempt(assessment_id: int):
    """
    Envía intento:
    payload = {
      "student_id": 1,
      "responses": { "question_id": [option_id, ...], ... }
    }
    """
    a = Assessment.query.get_or_404(assessment_id)
    if not a.published:
        return jsonify({"error": "assessment must be published"}), 409

    data = request.get_json(force=True, silent=True) or {}
    student_id = data.get("student_id")
    responses = data.get("responses") or {}

    student = User.query.get(student_id)
    if not student or student.role != "student":
        return jsonify({"error": "student_id must reference a student"}), 400

    # validar intentos máximos
    existing_attempts = Attempt.query.filter_by(student_id=student_id, assessment_id=assessment_id).all()
    if len(existing_attempts) >= a.max_attempts:
        return jsonify({"error": "max attempts reached"}), 409

    # calificar
    score = _calculate_score(responses, a)
    attempt = Attempt(student=student, assessment=a, score=score, finished=True)
    db.session.add(attempt)

    # actualizar calificación de curso según política
    existing_scores = [att.score for att in existing_attempts]
    aggregated = _apply_policy(existing_scores, score, a.policy)

    # upsert Grade
    grade = Grade.query.filter_by(student_id=student_id, course_id=a.course_id).first()
    if grade:
        grade.value = aggregated
    else:
        grade = Grade(student_id=student_id, course_id=a.course_id, value=aggregated)
        db.session.add(grade)

    res = commit_or_error()
    if not res.ok:
        return jsonify({"error": res.error}), res.status

    return jsonify({"attempt_id": attempt.id, "score": score, "course_grade": grade.value}), 201


@bp_assess.get("/<int:assessment_id>/attempts")
def list_attempts(assessment_id: int):
    a = Assessment.query.get_or_404(assessment_id)
    q = Attempt.query.filter_by(assessment_id=a.id).order_by(Attempt.created_at.desc())
    return jsonify(
        [
            {
                "id": at.id,
                "student_id": at.student_id,
                "score": at.score,
                "finished": at.finished,
                "created_at": at.created_at.isoformat(),
            }
            for at in q
        ]
    ), 200
