from dataclasses import dataclass
from pathlib import Path
from configparser import ConfigParser
import sys
from hytils import lightcyan
from .db import database_path

if sys.platform == "linux":
    root_path = Path(values['linux_cache_root'])
else:
    root_path = Path(__file__).resolve().parent.parent


@dataclass
class CacheDirectories:
    root: Path
    progressive: Path
    doc: Path
    audio: Path

    def __str__(self) -> str:
        lines: list[str] = [""]
        lines += [f"        {name:<22}: {value}" for name, value in vars(self).items()]
        return "\n".join(lines)



def _resolve(name: str, values: dict) -> Path:
    path = Path(values[name])
    if not path.is_absolute():
        path = root_path / path
    return path



def _get_directory(name: str, values: dict) -> Path:
    path = _resolve(name, values)

    if not path.exists() or sys.platform == "linux":
        path = _resolve(f"{name}_default", values)

    return path



@dataclass
class Directories:
    config: Path
    inputs: Path
    outputs: Path
    cache: CacheDirectories
    hashes: Path
    images: Path

    @classmethod
    def load(cls, database_path: Path) -> "Directories":

        filepath = database_path / "directories.ini"

        if not filepath.is_file():
            raise FileNotFoundError(
                f"Configuration file not found: {filepath}"
            )

        parser = ConfigParser()
        parser.read(filepath)

        values = {
            key: value.strip().strip('"\'').strip()
            for key, value in parser.items("directories")
        }

        inputs = _get_directory("inputs", values)
        outputs = _get_directory("outputs", values)
        cache = _get_directory("cache", values)
        cache_progressive = _get_directory("cache_progressive", values)
        audio = _get_directory("cache_audio", values)

        cache_doc = _resolve("cache_doc", values)
        if sys.platform == "linux" and not cache_doc.exists():
            cache_doc = _resolve("cache_doc_default")

        cache_audio = _resolve("cache_audio", values)
        if sys.platform == "linux" and not cache_audio.exists():
            cache_audio = _resolve("cache_audio_default")

        for path in (
            cache,
            cache_progressive,
            cache_doc,
            cache_audio,
        ):
            path.mkdir(parents=True, exist_ok=True)

        return cls(
            config=database_path,
            inputs=inputs,
            outputs=outputs,
            cache=CacheDirectories(
                root=cache,
                progressive=cache_progressive,
                doc=cache_doc,
                audio=cache_audio,
            ),
            hashes=_resolve("hashes", values),
            images=inputs / "img",
        )


    def __str__(self) -> str:
        lines: list[str] = [
            lightcyan(f"Directories:")
        ]
        lines += [f"    {name:<22}: {value}" for name, value in vars(self).items()]

        return "\n".join(lines)

DIRECTORIES: Directories = Directories.load(database_path)
print(DIRECTORIES)
