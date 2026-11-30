from dataclasses import dataclass
from pathlib import Path
from configparser import ConfigParser
import sys
from hytils import lightcyan
from .logger import logger
from .db import database_path

@dataclass
class CacheDirectories:
    root: Path
    progressive: Path
    doc: Path

    def __str__(self) -> str:
        lines: list[str] = [""]
        lines += [f"        {name:<22}: {value}" for name, value in vars(self).items()]
        return "\n".join(lines)


@dataclass
class Directories:
    config: Path
    inputs: Path
    outputs: Path
    cache: CacheDirectories
    hashes: Path
    audio: Path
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

        if sys.platform == "linux":
            root_path = Path(values['linux_cache_root'])
        else:
            root_path = Path(__file__).resolve().parent.parent

        def resolve(name: str) -> Path:
            path = Path(values[name])

            if not path.is_absolute():
                path = root_path / path

            return path

        def get_directory(name: str) -> Path:
            path = resolve(name)

            if not path.exists() or sys.platform == "linux":
                path = resolve(f"{name}_default")

            return path

        inputs = get_directory("inputs")
        outputs = get_directory("outputs")
        cache = get_directory("cache")
        cache_progressive = get_directory("cache_progressive")
        audio = get_directory("audio")

        cache_doc = resolve("cache_doc")
        if sys.platform == "linux" and not cache_doc.exists():
            cache_doc = resolve("cache_doc_default")

        for path in (
            cache,
            cache_progressive,
            cache_doc,
            audio,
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
            ),
            hashes=resolve("hashes"),
            audio=audio,
            images=inputs / "img",
        )


    def __str__(self) -> str:
        lines: list[str] = [
            lightcyan(f"Directories:")
        ]
        lines += [f"    {name:<22}: {value}" for name, value in vars(self).items()]

        return "\n".join(lines)

directories: Directories = Directories.load(database_path)
# print(directories)
