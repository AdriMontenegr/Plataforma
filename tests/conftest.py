# tests/conftest.py
import os
import uuid
import pytest
from sqlalchemy.pool import StaticPool

from app import create_app
from models import db, User

@pytest.fixture(scope="session")
def app():
    os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"

    app = create_app()
    app.config.update(
        TESTING=True,
        SQLALCHEMY_ENGINE_OPTIONS={
            "poolclass": StaticPool,
            "connect_args": {"check_same_thread": False},
        },
    )

    with app.app_context():
        db.drop_all()
        db.create_all()

        # Seed idempotente + emails únicos
        if not User.query.filter_by(role="teacher").first():
            t = User(
                name="Docente Uno",
                email=f"doc+{uuid.uuid4().hex[:8]}@demo.com",
                password_hash="x",
                role="teacher",
            )
            s = User(
                name="Estudiante Uno",
                email=f"alumno+{uuid.uuid4().hex[:8]}@demo.com",
                password_hash="x",
                role="student",
            )
            db.session.add_all([t, s])
            db.session.commit()
    return app

@pytest.fixture()
def client(app):
    return app.test_client()

@pytest.fixture()
def teacher_id(app):
    with app.app_context():
        return User.query.filter_by(role="teacher").first().id

@pytest.fixture()
def student_id(app):
    with app.app_context():
        return User.query.filter_by(role="student").first().id
