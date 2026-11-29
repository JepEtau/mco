from __future__ import annotations
from configparser import ConfigParser
import os
from pathlib import Path
from pprint import pprint
import sys

from hytils import lightcyan
from .directories import Directories
from .helpers import (
    nested_dict_set,
)
from .db import (
    db,
    database_path,
)



def parse_common_configuration(language:str=''):
    verbose = False

    if verbose:
        print(lightcyan("Parse common configuration, file: "), end='')

    db['common'] = dict()
    db_common: dict[str, str | list[str]] = db['common']


    # Get common configuration file
    filepath = database_path / "common.ini"
    if not Path(filepath).exists():
        sys.exit(f"[E] fichier de configuration manquant: {filepath}")
    try:
        config_general = ConfigParser()
        config_general.read(filepath)

        for k_section in config_general.sections():
            k_section: str
            if k_section.startswith('video_format'):
                continue

            db_common[k_section] = {}
            for _option in config_general.options(k_section):
                value = config_general.get(k_section, _option)
                db_common[k_section][_option] = value
    except:
        print("[E] parse_common_configuration: fichier de configuration non trouvé ou erroné: %s \n\n" % (filepath))
        sys.exit("Unexpected error:", sys.exc_info()[0])


    # Clean settings
    for k, v in db_common['settings'].items():
        for c in ['\"', '\'','\r', '\n']:
            v = v.replace(c, '')
        db_common['settings'][k] = v

    # # Directories
    # directories: dict[str, Path] = db_common['directories']
    # directories['config'] = database_path
    # for d in (
    #     'config',
    #     'inputs',
    #     'outputs',
    #     'cache',
    #     'cache_progressive',
    #     'cache_progressive_default',
    #     'cache_default',
    #     'cache_doc',
    #     'cache_doc_default',
    #     'hashes',
    #     'audio',
    #     'audio_default',
    # ):
    #     v: str = directories[d]
    #     for c in ['\"', '\r', '\n']:
    #         v = v.replace(c, '')
    #     directories[d] = Path(v)


    # root_path: Path = Path(__file__).resolve().parent.parent

    # # Clean
    # for d, v in directories.items():
    #     for c in ['\"', '\r', '\n']:
    #         v = v.replace(c, '')
    #     directories[d] = root_path / v

    # # Use default values
    # for d in (
    #     'cache',
    #     'cache_progressive',
    #     'audio',
    #     'inputs',
    #     'outputs',
    # ):
    #     if not directories[d].exists() or sys.platform == 'linux':
    #         directories[d] = directories[f"{d}_default"]
    #     try:
    #         del directories[f"{d}_default"]
    #     except:
    #         pass

    # if sys.platform == 'linux':
    #     d: str = 'cache_doc'
    #     if not directories[d].exists():
    #         directories[d] = directories[f"{d}_default"]
    #     try:
    #         del directories[f"{d}_default"]
    #     except:
    #         pass

    # for k in (
    #     'audio',
    #     'cache',
    #     'cache_doc',
    #     'cache_progressive',
    # ):
    #     directories[k].mkdirs(parents=True, exist_ok=True)

    # directories['images'] = directories['inputs'] / "img"

    # Others
    #===========================================================================

    # Discard editions
    try:
        editions_to_discard = list(db_common['editions']['discard'].replace(' ', '').split(','))
    except:
        editions_to_discard = list()
        pass
    nested_dict_set(
        db_common,
        keys=('editions', 'discard'),
        o=editions_to_discard,
    )
    if verbose:
        pprint(db)
        sys.exit()


    # Language
    #===========================================================================
    # lower priority: common.ini
    if 'language' not in db_common['settings'].keys():
        db_common['settings']['language'] = 'fr'

    # middle priority: 'en' file stored in database folder
    if (Path(database_path) / 'en').resolve().exists():
        db_common['settings']['language'] = 'en'

    # highest priority: argument
    if language != '':
        db_common['settings']['language'] = language


