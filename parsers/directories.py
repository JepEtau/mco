import logging
import sys
import tomllib
from dataclasses import dataclass, fields, is_dataclass
from pathlib import Path
from typing import Self
from hytils import lightcyan
from ._proxy import Slot
from .db import database_path
from .logger import logger

DIRECTORIES: Directories = Slot("DIRECTORIES")

_IS_LINUX = sys.platform == "linux"
_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _absolute(root: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def _pick(root: Path, configured: str, default: str) -> Path:
    """Chemin configuré s'il existe (hors Linux), sinon chemin par défaut."""
    path = _absolute(root, configured)
    if _IS_LINUX or not path.exists():
        path = _absolute(root, default)
    return path


def _format(obj: object, indent: int, width: int = 22) -> list[str]:
    pad = " " * indent
    lines = []

    for f in fields(obj):
        value = getattr(obj, f.name)

        if is_dataclass(value):
            lines.append(f"{pad}{f.name:<{width}}:")
            lines.extend(_format(value, indent + 4, width - 4))
        else:
            lines.append(f"{pad}{f.name:<{width}}: {value}")

    return lines


def _resolve_cache_dir(root: Path, configured: str, default: str) -> Path:
    target = _absolute(root, configured)
    if _IS_LINUX:
        target = _absolute(root, default)
    else:
        try:
            target.mkdir(parents=True, exist_ok=True)
            return target
        except OSError:
            target = _absolute(root, default)

    target.mkdir(parents=True, exist_ok=True)
    return target




@dataclass(slots=True)
class CacheDirectories:
    root: Path
    progressive: Path
    doc: Path
    audio: Path

    def __str__(self) -> str:
        return "\n".join(_format(self, indent=8, width=18))



@dataclass(slots=True)
class Directories:
    config: Path
    inputs: Path
    outputs: Path
    cache: CacheDirectories
    hashes: Path
    images: Path

    @classmethod
    def load(cls, config_dir: Path) -> Self:
        filepath = config_dir / "directories.toml"

        try:
            with filepath.open("rb") as file:
                data = tomllib.load(file)
        except FileNotFoundError:
            raise FileNotFoundError(f"Configuration file not found: {filepath}") from None

        paths, defaults = data["paths"], data["defaults"]
        root = Path(data["linux"]["root"]) if _IS_LINUX else _PROJECT_ROOT

        inputs = _pick(root, paths["inputs"], defaults["inputs"])
        outputs = _pick(root, paths["outputs"], defaults["outputs"])

        cache = CacheDirectories(**{
            name: _resolve_cache_dir(root, paths["cache"][name], defaults["cache"][name])
            for name in ("root", "progressive", "doc", "audio")
        })

        for path in (cache.root, cache.progressive, cache.doc, cache.audio):
            path.mkdir(parents=True, exist_ok=True)

        return cls(
            config=config_dir,
            inputs=inputs,
            outputs=outputs,
            cache=cache,
            hashes=_absolute(root, paths["hashes"]),
            images=inputs / "img",
        )

    def __str__(self) -> str:
        return "\n".join(_format(self, indent=4, width=22))



def parse_directory_settings() -> None:
    loaded = Directories.load(database_path)
    DIRECTORIES._set(loaded)
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug(lightcyan("Directories:\n") + str(DIRECTORIES))
