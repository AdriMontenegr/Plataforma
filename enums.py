# enums.py
from enum import Enum

class CourseState(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    RETIRED = "retired"

class Policy(str, Enum):
    BEST = "best"
    LAST = "last"
    AVG = "avg"
