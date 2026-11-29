from utils.path_utils import absolute_path
from pathlib import Path

database_path = absolute_path(
    Path(__file__).resolve().parent.parent / "db"
)

db = dict()
