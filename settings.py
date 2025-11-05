import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SQLALCHEMY_DATABASE_URI = os.environ.get(
    "DATABASE_URL",
    f"sqlite:///{os.path.join(BASE_DIR, 'plataforma.db')}"
)
SQLALCHEMY_TRACK_MODIFICATIONS = False
JSON_SORT_KEYS = False
