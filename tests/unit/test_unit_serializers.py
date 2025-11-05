from datetime import datetime
from models import Course, Enrollment
from courses import course_to_dict, enrollment_to_dict

def test_course_to_dict_shape(teacher_id):
    c = Course(title="X", description="Descripcion valida para test", teacher_id=teacher_id, state="draft")
    c.created_at = c.updated_at = datetime(2024, 1, 1)
    d = course_to_dict(c)
    assert d["title"] == "X"
    assert isinstance(d["modules"], list)
    assert d["created_at"].startswith("2024-01-01")

def test_enrollment_to_dict_shape(student_id):
    e = Enrollment(student_id=student_id, course_id=999, status="active")
    e.created_at = e.updated_at = datetime(2024, 1, 1)
    d = enrollment_to_dict(e)
    assert d["status"] == "active"
    assert "created_at" in d and d["created_at"].startswith("2024-01-01")
