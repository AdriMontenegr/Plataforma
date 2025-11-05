# dbutils.py
from typing import Tuple, Dict, Any
from sqlalchemy.exc import IntegrityError
from models import db

def commit_or_error(ok_payload: Dict[str, Any], status_ok: int = 201) -> Tuple[Dict[str, Any], int]:
    try:
        db.session.commit()
        return ok_payload, status_ok
    except IntegrityError as ie:
        db.session.rollback()
        return {"error": "integrity", "detail": str(ie)}, 400
    except Exception as ex:
        db.session.rollback()
        return {"error": "db", "detail": str(ex)}, 500
