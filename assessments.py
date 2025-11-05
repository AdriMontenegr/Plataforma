# assessments.py
# Endpoints de Evaluaciones (crear/publicar/preguntas/opciones/intentios)
# Usa capa de servicio para submit de intentos y helper de commit/rollback.

from __future__ import annotations

from typing import Any, Dict, List

from flask import Blueprint, request, jsonify
from sqlalchemy.exc import IntegrityError

from models import db, Assessment, Question, Option, Attempt
from dbutils import commit_or_error
from assessments_service import submit_attempt_service  # capa de dominio
from enums import Policy

# Si tienes schemas en schemas.py, mantenlos:
try:
    from schemas import (
        AssessmentCreateSchema,
        AssessmentUpdateSchema,
        QuestionCreateSchema,
        OptionCreateSchema,
    )
    _HAS_SCHEMAS = True
except Exception:
    # fallback simple si no existen los schemas (validación mínima)
    _HAS_SCHEMAS = False

bp_assess = Blueprint("assessments", __name__, url_prefix="/assessments")


# =========================
# Serializadores (JSON)
# =========================

def option_to_dict(opt: Option) -> Dict[str, Any]:
    return {
        "id": opt.id,
        "text": opt.text,
        "correct": bool(opt.correct),
        "question_id": opt.question_id,
    }


def question_to_dict(q: Question, with_options: bool = True) -> Dict[str, Any]:
    data = {
        "id": q.id,
        "text": q.text,
        "kind": q.kind,  # e.g., "mc" (choice), "tf", etc.
        "assessment_id": q.assessment_id,
    }
    if with_options:
        data["options"] = [option_to_dict(o) for o in q.options]
    return data


def attempt_to_dict(a: Attempt) -> Dict[str, Any]:
    return {
        "id": a.id,
        "assessment_id": a.assessment_id,
        "student_id": a.student_id,
        "score": a.score,
        "finished": bool(a.finished),
        "created_at": a.created_at.isoformat() if a.created_at else None,
    }


def assessment_to_dict(a: Assessment, with_children: bool = True) -> Dict[str, Any]:
    data = {
        "id": a.id,
        "title": a.title,
        "course_id": a.course_id,
        "max_attempts": a.max_attempts,
        "policy": a.policy,  # "best" | "last" | "avg"
        "published": bool(a.published),
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "updated_at": a.updated_at.isoformat() if a.updated_at else None,
    }
    if with_children:
        data["questions"] = [question_to_dict(q, with_options=True) for q in a.questions]
    return data


# =========================
# Helpers de validación
# =========================

def _validate_policy(policy: str) -> bool:
    return policy in (Policy.BEST.value, Policy.LAST.value, Policy.AVG.value)


def _ensure_can_publish(a: Assessment) -> Dict[str, Any] | None:
    """Requiere al menos 1 pregunta con al menos 1 opción para publicar."""
    if not a.questions:
        return {"error": "cannot publish without questions"}
    for q in a.questions:
        if not q.options:
            return {"error": f"question {q.id} has no options"}
    return None


def _load_json() -> Dict[str, Any]:
    return request.get_json(silent=True) or {}


# =========================
# Rutas CRUD de Assessment
# =========================

@bp_assess.post("/")
def create_assessment():
    payload = _load_json()

    if _HAS_SCHEMAS:
        data = AssessmentCreateSchema().load(payload)
    else:
        # Validación mínima si no tienes schemas
        data = {
            "title": payload.get("title"),
            "course_id": payload.get("course_id"),
            "max_attempts": payload.get("max_attempts", 1),
            "policy": payload.get("policy", Policy.BEST.value),
        }
        if not data["title"] or not isinstance(data["course_id"], int):
            return {"error": "invalid payload"}, 400
        if not _validate_policy(data["policy"]):
            return {"error": "invalid policy"}, 400

    a = Assessment(
        title=data["title"],
        course_id=data["course_id"],
        max_attempts=int(data.get("max_attempts", 1)),
        policy=data.get("policy", Policy.BEST.value),
        published=False,
    )
    db.session.add(a)
    return commit_or_error(assessment_to_dict(a))


@bp_assess.get("/<int:aid>")
def get_assessment(aid: int):
    a = Assessment.query.get_or_404(aid)
    return jsonify(assessment_to_dict(a, with_children=True)), 200


@bp_assess.patch("/<int:aid>")
def update_assessment(aid: int):
    a = Assessment.query.get_or_404(aid)
    payload = _load_json()

    if _HAS_SCHEMAS:
        data = AssessmentUpdateSchema().load(payload)
    else:
        data = payload

    title = data.get("title")
    if title:
        a.title = title

    if "max_attempts" in data and data["max_attempts"] is not None:
        try:
            a.max_attempts = int(data["max_attempts"])
        except Exception:
            return {"error": "max_attempts must be integer"}, 400

    if "policy" in data and data["policy"]:
        if not _validate_policy(data["policy"]):
            return {"error": "invalid policy"}, 400
        a.policy = data["policy"]

    return commit_or_error(assessment_to_dict(a), status_ok=200)


@bp_assess.delete("/<int:aid>")
def delete_assessment(aid: int):
    a = Assessment.query.get_or_404(aid)
    db.session.delete(a)
    return commit_or_error({"status": "deleted"}, status_ok=200)


@bp_assess.post("/<int:aid>/publish")
def publish_assessment(aid: int):
    a = Assessment.query.get_or_404(aid)
    if a.published:
        return {"error": "already published"}, 409

    err = _ensure_can_publish(a)
    if err:
        return err, 409

    a.published = True
    return commit_or_error(assessment_to_dict(a), status_ok=200)


# =========================
# Preguntas y Opciones
# =========================

@bp_assess.post("/<int:aid>/questions")
def add_question(aid: int):
    a = Assessment.query.get_or_404(aid)
    payload = _load_json()

    if _HAS_SCHEMAS:
        data = QuestionCreateSchema().load(payload)
    else:
        data = {
            "text": payload.get("text"),
            "kind": payload.get("kind", "mc"),  # multiple-choice por defecto
        }
        if not data["text"] or not isinstance(data["text"], str):
            return {"error": "invalid question text"}, 400

    q = Question(
        text=data["text"],
        kind=data.get("kind", "mc"),
        assessment_id=a.id,
    )
    db.session.add(q)
    return commit_or_error(question_to_dict(q), status_ok=201)


@bp_assess.post("/questions/<int:qid>/options")
def add_option(qid: int):
    q = Question.query.get_or_404(qid)
    payload = _load_json()

    if _HAS_SCHEMAS:
        data = OptionCreateSchema().load(payload)
    else:
        data = {
            "text": payload.get("text"),
            "correct": bool(payload.get("correct", False)),
        }
        if not data["text"]:
            return {"error": "invalid option text"}, 400

    o = Option(
        text=data["text"],
        correct=bool(data.get("correct", False)),
        question_id=q.id,
    )
    db.session.add(o)
    return commit_or_error(option_to_dict(o), status_ok=201)


# =========================
# Intentos (Attempts)
# =========================

@bp_assess.get("/<int:aid>/attempts")
def list_attempts(aid: int):
    a = Assessment.query.get_or_404(aid)
    # Simple: todos los intentos de esa evaluación
    atts = Attempt.query.filter_by(assessment_id=a.id).order_by(Attempt.created_at.desc()).all()
    return jsonify([attempt_to_dict(x) for x in atts]), 200


@bp_assess.post("/<int:aid>/attempts")
def submit_attempt(aid: int):
    a = Assessment.query.get_or_404(aid)
    if not a.published:
        return {"error": "assessment not published"}, 409

    data = _load_json()
    student_id = data.get("student_id")
    if not isinstance(student_id, int):
        return {"error": "bad request", "detail": "student_id required"}, 400

    responses = data.get("responses", {})
    if not isinstance(responses, dict):
        return {"error": "bad request", "detail": "responses must be an object"}, 400

    # Límite de intentos (si lo gestionas aquí; si ya lo haces en el servicio, omite este bloque)
    if a.max_attempts is not None and a.max_attempts > 0:
        count = Attempt.query.filter_by(assessment_id=a.id, student_id=student_id).count()
        if count >= a.max_attempts:
            return {"error": "max attempts reached"}, 409

    try:
        final = submit_attempt_service(a, student_id, responses)
        # commit con helper (retorna 201 por defecto)
        return commit_or_error({"score": final}, status_ok=201)
    except IntegrityError as ie:
        db.session.rollback()
        return {"error": "integrity", "detail": str(ie)}, 400
    except KeyError as ke:
        db.session.rollback()
        return {"error": "bad request", "detail": str(ke)}, 400
    except Exception as ex:
        db.session.rollback()
        return {"error": "server", "detail": str(ex)}, 500
