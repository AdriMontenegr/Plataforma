from marshmallow import Schema, fields, validate


class PaginationQuery(Schema):
    page = fields.Int(load_default=1, validate=validate.Range(min=1))
    per_page = fields.Int(load_default=10, validate=validate.Range(min=1, max=100))


class CourseCreateSchema(Schema):
    title = fields.Str(required=True, validate=validate.Length(min=3, max=160))
    description = fields.Str(required=True, validate=validate.Length(min=3))
    teacher_id = fields.Int(required=True)


class CourseUpdateSchema(Schema):
    title = fields.Str(validate=validate.Length(min=3, max=160))
    description = fields.Str(validate=validate.Length(min=3))
    state = fields.Str(validate=validate.OneOf(["draft", "published", "retired"]))


class EnrollmentSchema(Schema):
    student_id = fields.Int(required=True)


class AssessmentCreateSchema(Schema):
    title = fields.Str(required=True, validate=validate.Length(min=3, max=160))
    course_id = fields.Int(required=True)
    max_attempts = fields.Int(load_default=1, validate=validate.Range(min=1, max=10))
    policy = fields.Str(load_default="best", validate=validate.OneOf(["best", "last", "avg"]))
