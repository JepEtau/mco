from pathlib import Path
from pprint import pprint
from .directories import Directories
database_path = Path(__file__).resolve().parent.parent / "db"
db = {}

directories: Directories = Directories.load(database_path)
print(directories)

