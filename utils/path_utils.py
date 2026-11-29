import os
from pathlib import Path
import tempfile
from typing import Literal


pathAccess: dict = {
    'r': os.R_OK,
    'w': os.W_OK,
    'rw': os.O_RDWR,
}


def is_access_granted(path: str | Path, access: Literal['r', 'w', 'rw']):
    return os.access(str(path), mode=pathAccess[access])


def path_split(fp: str | Path) -> tuple[str, str, str]:
    """Returns the [directory, basename, extension]
    of the given filepath.
    """
    p = Path(fp)
    parent = str(p.parent) if p.parent != Path('.') and str(p.parent) != '' else ''
    return parent, p.stem, p.suffix.lower()


def os_path_basename(fp: str | Path) -> str:
    """Return the basename without extension"""
    return Path(fp).stem


def get_extension(fp: str | Path) -> str:
    """Returns the extensions in lower case"""
    return Path(fp).suffix.lower()


def absolute_path(path: str | Path) -> str:
    if path is not None and path != "":
        return str(Path(path).expanduser().resolve())
    return path


def get_app_tempdir() -> str:
    tmp_dirname: str = str(
        Path(tempfile.gettempdir()) / Path(__file__).resolve().parent.parent.name
    )
    return tmp_dirname
