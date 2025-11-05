from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Any, Tuple

from flask import Blueprint, request, jsonify
from sqlalchemy.exc import SQLAlchemyError

from models import db, Course, Module, Material, Enrollment, User
from schemas import CourseCreateSchema, CourseUpdateSchema, EnrollmentSchema, PaginationQuery

bp_courses = Blueprint("courses", __name__, url_prefix="/courses")

# =========================
# Utilidades y validaciones
# =========================

@dataclass
class ServiceResult:
    ok: bool
    data: Dict[str, Any] | None = None
    error: str | None = None
    status: int = 200


def parse_json(schema, source: Dict[str, Any]) -> Tuple[Dict[str, Any] | None, Dict[str, str] | None]:
    """
    Valida y deserializa datos de entrada usando un schema Marshmallow.
    Retorna (data, errors)
    """
    try:
        return schema.load(source), None
    except Exception as exc:
        # Marshmallow ya trae estructura de errores; normalizamos
        return None, getattr(exc, "messages", {"_error": "invalid payload"})


def handle_db_commit() -> ServiceResult:
    """Intenta commit y captura errores de base de datos."""
    try:
        db.session.commit()
        return ServiceResult(ok=True)
    except SQLAlchemyError as exc:
        db.session.rollback()
        return ServiceResult(ok=False, error=str(exc), status=500)


def ensure_teacher(user_id: int) -> bool:
    user = User.query.get(user_id)
    return bool(user and user.role == "teacher")


def course_to_dict(course: Course) -> Dict[str, Any]:
    """Serializa entidad Course a dict (vista resumida)."""
    return {
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "state": course.state,
        "teacher_id": course.teacher_id,
        "modules": [{"id": m.id, "title": m.title, "order": m.order} for m in course.modules],
        "materials": [{"id": x.id, "kind": x.kind, "url": x.url} for x in course.materials],
        "created_at": course.created_at.isoformat(),
        "updated_at": course.updated_at.isoformat(),
    }


def enrollment_to_dict(enr: Enrollment) -> Dict[str, Any]:
    return {
        "id": enr.id,
        "status": enr.status,
        "student_id": enr.student_id,
        "course_id": enr.course_id,
        "created_at": enr.created_at.isoformat(),
    }

# =========
# Endpoints
# =========

@bp_courses.get("/")
def list_courses():
    """Listado con paginación y filtro de estado/título."""
    query_args = PaginationQuery().load(request.args)
    q = Course.query

    state = request.args.get("state")
    title = request.args.get("title")
    if state:
        q = q.filter(Course.state == state)
    if title:
        q = q.filter(Course.title.ilike(f"%{title}%"))

    page = q.order_by(Course.created_at.desc()).paginate(
        page=query_args["page"], per_page=query_args["per_page"], error_out=False
    )
    return jsonify(
        {
            "items": [course_to_dict(c) for c in page.items],
            "page": page.page,
            "per_page": page.per_page,
            "total": page.total,
        }
    ), 200


@bp_courses.post("/")
def create_course():
    """Crea curso (solo docentes)."""
    payload, errors = parse_json(CourseCreateSchema(), request.get_json(force=True, silent=True) or {})
    if errors:
        return jsonify({"errors": errors}), 400

    if not ensure_teacher(payload["teacher_id"]):
        return jsonify({"error": "teacher_id must reference a teacher role"}), 400

    course = Course(
        title=payload["title"],
        description=payload["description"],
        teacher_id=payload["teacher_id"],
        state="draft",
    )
    db.session.add(course)
    commit = handle_db_commit()
    if not commit.ok:
        return jsonify({"error": commit.error}), commit.status
    return jsonify(course_to_dict(course)), 201


@bp_courses.get("/<int:course_id>")
def get_course(course_id: int):
    course = Course.query.get_or_404(course_id)
    return jsonify(course_to_dict(course)), 200


@bp_courses.patch("/<int:course_id>")
def update_course(course_id: int):
    """Actualiza campos básicos o estado del curso."""
    payload, errors = parse_json(CourseUpdateSchema(), request.get_json(force=True, silent=True) or {})
    if errors:
        return jsonify({"errors": errors}), 400

    course = Course.query.get_or_404(course_id)

    if "title" in payload:
        course.title = payload["title"]
    if "description" in payload:
        course.description = payload["description"]
    if "state" in payload:
        course.state = payload["state"]

    commit = handle_db_commit()
    if not commit.ok:
        return jsonify({"error": commit.error}), commit.status
    return jsonify(course_to_dict(course)), 200


@bp_courses.delete("/<int:course_id>")
def delete_course(course_id: int):
    course = Course.query.get_or_404(course_id)
    db.session.delete(course)
    commit = handle_db_commit()
    if not commit.ok:
        return jsonify({"error": commit.error}), commit.status
    return jsonify({"status": "deleted"}), 200


# ---- Módulos y Materiales (subrecursos) ----

@bp_courses.post("/<int:course_id>/modules")
def add_module(course_id: int):
    course = Course.query.get_or_404(course_id)
    data = request.get_json(force=True, silent=True) or {}
    title = data.get("title")
    order = int(data.get("order", 1))
    if not title or len(title) < 3:
        return jsonify({"error": "title required (min 3)"}), 400

    module = Module(title=title, order=order, course=course)
    db.session.add(module)
    commit = handle_db_commit()
    if not commit.ok:
        return jsonify({"error": commit.error}), commit.status
    return jsonify(course_to_dict(course)), 201


@bp_courses.post("/<int:course_id>/materials")
def add_material(course_id: int):
    course = Course.query.get_or_404(course_id)
    data = request.get_json(force=True, silent=True) or {}
    kind = data.get("kind")
    url = data.get("url")
    if kind not in {"pdf", "video", "link"}:
        return jsonify({"error": "kind must be one of: pdf|video|link"}), 400
    if not url:
        return jsonify({"error": "url required"}), 400

    material = Material(kind=kind, url=url, course=course)
    db.session.add(material)
    commit = handle_db_commit()
    if not commit.ok:
        return jsonify({"error": commit.error}), commit.status
    return jsonify(course_to_dict(course)), 201


# ---- Inscripciones ----

@bp_courses.post("/<int:course_id>/enroll")
def enroll_student(course_id: int):
    """Inscribe estudiante en curso (si no está inscrito y curso publicado)."""
    payload, errors = parse_json(EnrollmentSchema(), request.get_json(force=True, silent=True) or {})
    if errors:
        return jsonify({"errors": errors}), 400

    course = Course.query.get_or_404(course_id)
    if course.state != "published":
        return jsonify({"error": "course must be published to enroll"}), 409

    student = User.query.get(payload["student_id"])
    if not student or student.role != "student":
        return jsonify({"error": "student_id must reference a student"}), 400

    duplicate = Enrollment.query.filter_by(student_id=student.id, course_id=course.id, status="active").first()
    if duplicate:
        return jsonify({"error": "already enrolled"}), 409

    enr = Enrollment(student=student, course=course, status="active")
    db.session.add(enr)
    commit = handle_db_commit()
    if not commit.ok:
        return jsonify({"error": commit.error}), commit.status

    return jsonify(enrollment_to_dict(enr)), 201


@bp_courses.get("/<int:course_id>/enrollments")
def list_enrollments(course_id: int):
    Course.query.get_or_404(course_id)
    q = Enrollment.query.filter_by(course_id=course_id).order_by(Enrollment.created_at.desc())
    return jsonify([enrollment_to_dict(x) for x in q]), 200


@bp_courses.patch("/enrollments/<int:enrollment_id>/cancel")
def cancel_enrollment(enrollment_id: int):
    enr = Enrollment.query.get_or_404(enrollment_id)
    enr.status = "cancelled"
    commit = handle_db_commit()
    if not commit.ok:
        return jsonify({"error": commit.error}), commit.status
    return jsonify(enrollment_to_dict(enr)), 200


# ---- Publicación / Ciclo de vida ----

@bp_courses.post("/<int:course_id>/publish")
def publish_course(course_id: int):
    course = Course.query.get_or_404(course_id)
    if course.state == "published":
        return jsonify({"error": "already published"}), 409
    course.state = "published"
    commit = handle_db_commit()
    if not commit.ok:
        return jsonify({"error": commit.error}), commit.status
    return jsonify(course_to_dict(course)), 200


@bp_courses.post("/<int:course_id>/retire")
def retire_course(course_id: int):
    course = Course.query.get_or_404(course_id)
    course.state = "retired"
    commit = handle_db_commit()
    if not commit.ok:
        return jsonify({"error": commit.error}), commit.status
    return jsonify(course_to_dict(course)), 200
