from __future__ import annotations

import logging
import sys
import tomllib
from pprint import pformat

from hytils import lightcyan

from .db import DB, database_path
from .logger import logger

COMMON_SETTINGS: dict | None = None

def parse_common_settings(language: str = '') -> None:
    filepath = database_path / "common.toml"

    if not filepath.is_file():
        sys.exit(f"[E] fichier de configuration manquant: {filepath}")

    try:
        with filepath.open("rb") as file:
            data = tomllib.load(file)

        # Ignore video_format sections
        DB['common'] = {key: value for key, value in data.items()}

    except (OSError, tomllib.TOMLDecodeError) as exc:
        sys.exit(
            f"[E] parse_common_configuration: "
            f"fichier de configuration erroné: {filepath}\n{exc}"
        )

    db_common = DB['common']

    # Editions to discard
    db_common.setdefault('editions', {}).setdefault('discard', [])

    # Settings
    settings = db_common.setdefault('settings', {})

    # Language
    # ------------------------------------------------------------------
    # Lowest priority: common.toml
    settings.setdefault('language', 'fr')

    # Middle priority: 'en' file stored in database folder
    if (database_path / 'en').resolve().exists():
        settings['language'] = 'en'

    # Highest priority: argument
    if language:
        settings['language'] = language

    if logger.isEnabledFor(logging.DEBUG):
        logger.debug(lightcyan("Common settings:\n    ") + pformat(db_common))
