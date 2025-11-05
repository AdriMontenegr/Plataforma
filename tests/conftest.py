import os
import pytest
from app import create_app
from models import db, User

@pytest.fixture(scope="session")
def app():
    os.environ["DATABASE_URL"] = "sqlite://"  # DB en memoria para tests
    app = create_app()
    app.config.update(TESTING=True)
    with app.app_context():
        db.create_all()
        # seed mínimo
        t = User(name="Docente Uno", email="doc@demo.com", password_hash="x", role="teacher")
        s = User(name="Estudiante Uno", email="alumno@demo.com", password_hash="x", role="student")
        db.session.add_all([t, s]); db.session.commit()
    yield app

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
