import sys
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Self

from hytils import lightcyan

from .db import database_path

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


def _format(obj: object, indent: int) -> list[str]:
    pad = " " * indent
    return [f"{pad}{f.name:<22}: {getattr(obj, f.name)}" for f in fields(obj)]


@dataclass(frozen=True, slots=True)
class CacheDirectories:
    root: Path
    progressive: Path
    doc: Path
    audio: Path

    def __str__(self) -> str:
        return "\n".join(["", *_format(self, 8)])


@dataclass(frozen=True, slots=True)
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
            raise FileNotFoundError(
                f"Configuration file not found: {filepath}"
            ) from None

        paths, defaults = data["paths"], data["defaults"]
        root = Path(data["linux"]["root"]) if _IS_LINUX else _PROJECT_ROOT

        inputs = _pick(root, paths["inputs"], defaults["inputs"])
        outputs = _pick(root, paths["outputs"], defaults["outputs"])

        cache = CacheDirectories(**{
            name: _pick(root, paths["cache"][name], defaults["cache"][name])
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
        return "\n".join([lightcyan("Directories:"), *_format(self, 4)])


DIRECTORIES: Directories = Directories.load(database_path)
print(DIRECTORIES)
