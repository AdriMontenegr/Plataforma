from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class TimestampMixin:
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class User(db.Model, TimestampMixin):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(32), nullable=False)  # student|teacher|admin

    enrollments = db.relationship("Enrollment", back_populates="student", lazy="dynamic")
    courses = db.relationship("Course", back_populates="teacher", lazy="dynamic")
    messages = db.relationship("Message", back_populates="author", lazy="dynamic")
    notifications = db.relationship("Notification", back_populates="user", lazy="dynamic")


class Course(db.Model, TimestampMixin):
    __tablename__ = "courses"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    state = db.Column(db.String(24), nullable=False, default="draft")  # draft|published|retired
    teacher_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    teacher = db.relationship("User", back_populates="courses")
    modules = db.relationship("Module", back_populates="course", cascade="all,delete-orphan")
    materials = db.relationship("Material", back_populates="course", cascade="all,delete-orphan")
    enrollments = db.relationship("Enrollment", back_populates="course", cascade="all,delete-orphan")
    assessments = db.relationship("Assessment", back_populates="course", cascade="all,delete-orphan")
    grades = db.relationship("Grade", back_populates="course", cascade="all,delete-orphan")


class Module(db.Model, TimestampMixin):
    __tablename__ = "modules"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    order = db.Column(db.Integer, nullable=False, default=1)

    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)
    course = db.relationship("Course", back_populates="modules")


class Material(db.Model, TimestampMixin):
    __tablename__ = "materials"
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(24), nullable=False)  # pdf|video|link
    url = db.Column(db.String(255), nullable=False)

    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)
    course = db.relationship("Course", back_populates="materials")


class Enrollment(db.Model, TimestampMixin):
    __tablename__ = "enrollments"
    id = db.Column(db.Integer, primary_key=True)
    status = db.Column(db.String(24), nullable=False, default="active")  # active|cancelled

    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)

    student = db.relationship("User", back_populates="enrollments")
    course = db.relationship("Course", back_populates="enrollments")


class Assessment(db.Model, TimestampMixin):
    __tablename__ = "assessments"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    max_attempts = db.Column(db.Integer, nullable=False, default=1)
    policy = db.Column(db.String(24), nullable=False, default="best")  # best|last|avg
    published = db.Column(db.Boolean, default=False)

    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)
    course = db.relationship("Course", back_populates="assessments")
    questions = db.relationship("Question", back_populates="assessment", cascade="all,delete-orphan")
    attempts = db.relationship("Attempt", back_populates="assessment", cascade="all,delete-orphan")


class Question(db.Model, TimestampMixin):
    __tablename__ = "questions"
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    kind = db.Column(db.String(12), nullable=False)  # mc|tf

    assessment_id = db.Column(db.Integer, db.ForeignKey("assessments.id"), nullable=False)
    assessment = db.relationship("Assessment", back_populates="questions")
    options = db.relationship("Option", back_populates="question", cascade="all,delete-orphan")


class Option(db.Model, TimestampMixin):
    __tablename__ = "options"
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(255), nullable=False)
    correct = db.Column(db.Boolean, default=False)

    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False)
    question = db.relationship("Question", back_populates="options")


class Attempt(db.Model, TimestampMixin):
    __tablename__ = "attempts"
    id = db.Column(db.Integer, primary_key=True)
    score = db.Column(db.Float, nullable=False, default=0.0)
    finished = db.Column(db.Boolean, default=False)

    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    assessment_id = db.Column(db.Integer, db.ForeignKey("assessments.id"), nullable=False)

    student = db.relationship("User")
    assessment = db.relationship("Assessment", back_populates="attempts")


class Grade(db.Model, TimestampMixin):
    __tablename__ = "grades"
    id = db.Column(db.Integer, primary_key=True)
    value = db.Column(db.Float, nullable=False, default=0.0)

    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)

    student = db.relationship("User")
    course = db.relationship("Course", back_populates="grades")


class Message(db.Model, TimestampMixin):
    __tablename__ = "messages"
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)

    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)

    author = db.relationship("User", back_populates="messages")
    course = db.relationship("Course")


class Notification(db.Model, TimestampMixin):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(48), nullable=False)  # assessment_published, certificate_issued, etc.
    read = db.Column(db.Boolean, default=False)

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    user = db.relationship("User", back_populates="notifications")
