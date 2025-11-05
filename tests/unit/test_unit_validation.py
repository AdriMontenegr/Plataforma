import pytest
from marshmallow import ValidationError
from schemas import CourseCreateSchema, CourseUpdateSchema, PaginationQuery, AssessmentCreateSchema

def test_course_create_valid():
    data = {"title": "Curso A", "description": "Desc", "teacher_id": 1}
    out = CourseCreateSchema().load(data)
    assert out["title"] == "Curso A"

def test_course_create_invalid_short_title():
    with pytest.raises(ValidationError):
        CourseCreateSchema().load({"title": "A", "description": "D", "teacher_id": 1})

def test_course_update_state_allowed():
    out = CourseUpdateSchema().load({"state": "published"})
    assert out["state"] == "published"

def test_course_update_state_invalid():
    with pytest.raises(ValidationError):
        CourseUpdateSchema().load({"state": "xx"})

def test_pagination_defaults():
    out = PaginationQuery().load({})
    assert out["page"] == 1 and out["per_page"] == 10

def test_assessment_create_valid():
    out = AssessmentCreateSchema().load({"title":"Quiz","course_id":1,"max_attempts":2,"policy":"best"})
    assert out["max_attempts"] == 2

def test_assessment_create_policy_invalid():
    with pytest.raises(ValidationError):
        AssessmentCreateSchema().load({"title":"Quiz","course_id":1,"policy":"weird"})
