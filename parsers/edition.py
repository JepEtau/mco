from __future__ import annotations
from configparser import ConfigParser
import sys
from pathlib import Path
from pprint import pprint
import re
from hytils import lightcyan, lightgreen, lightgrey, red, yellow
from ._keys import ep_key
from .logger import logger
from .db import DB, database_path
from .directories import DIRECTORIES


#===========================================================================
#
#   Parse common configuration file
#
#===========================================================================
def parser_edition_common(db_common: dict, filename: Path, verbose=False):
    db_common = DB['common']

    if not filename.exists():
        sys.exit(f"[E] fichier de configuration manquant: {filename}")
    try:
        config_general = ConfigParser()
        config_general.read(filename)
        for k_section in config_general.sections():
            if k_section not in db_common.keys():
                db_common[k_section] = {}
            for _option in config_general.options(k_section):
                value = config_general.get(k_section, _option)
                db_common[k_section][_option] = value
    except:
        print("parser_edition_common: [E] fichier de configuration non trouvé ou erroné: %s \n\n" % (filename))
        sys.exit("Unexpected error:", sys.exc_info()[0])



#===========================================================================
#
#   Get editions from folder
#
#===========================================================================
def parse_editions():
    db_common = DB['common']

    logger.debug(lightcyan(f"parse edition folders:"))

    inputs_dir: Path = DIRECTORIES.inputs
    if 'editions' not in DB:
        DB['editions'] = {}
    db_editions = DB['editions']
    available_editions = []

    # Get directory path
    if not inputs_dir.is_dir():
        sys.exit(red(f"Error: parse_editions: mkv folder {inputs_dir} is not a valid folder"))

    # List directories and files
    #   append it to the global dictionary
    for folder in inputs_dir.iterdir():
        # list of folders in mkv files
        f_edition: Path = inputs_dir / folder
        logger.debug(lightgrey(f"\t{folder}"))

        if f_edition.is_dir():
            # Edition found
            # logger.debug(f"    found folder(edition)={folder}")
            edition_name: str = folder.name
            db_editions[edition_name] = {
                'inputs': {
                    'video': {},
                    'audio': {},
                }
            }

            inputs = db_editions[edition_name]['inputs']

            # List episodes and their input files for each edition
            for filepath in f_edition.iterdir():
                filename = filepath.name
                if filepath.is_file():
                    # logger.debug(f"    search ep no. from {filename}")
                    if (tmp := re.search(
                        re.compile(r"^([a-z_a-z0-9]+)_ep([0-9]{2})(?:-([0-9]{2}))?"),
                        str(filename))
                    ):
                        tmp: re.Match
                        if tmp.group(1) == edition_name:
                            # single episode or first episode in this file
                            ep_no = int(tmp.group(2))
                            k_ep = ep_key(ep_no)
                            # Video with or w/out audio
                            extension: str = filepath.suffix
                            if extension in (".mkv", ".mpg"):
                                inputs['video'][k_ep] = filepath
                                if k_ep not in inputs['audio']:
                                    # use this file by default as the audio src
                                    inputs['audio'][k_ep] = filepath

                                if tmp.group(3) is not None:
                                    # multiple episode in this file
                                    for i in range(ep_no+1, int(tmp.group(3))+1):
                                        k_ep = ep_key(i)
                                        inputs['video'][k_ep] = filepath
                                        if k_ep not in inputs['audio']:
                                            # use this file by default as the audio src
                                            inputs['audio'][k_ep] = filepath
                            # Audio
                            elif extension == ".wav":
                                inputs['audio'][k_ep] = filepath
                                if tmp.group(3) is not None:
                                    # multiple episode in this file
                                    for i in range(ep_no+1, int(tmp.group(3))+1):
                                        inputs['audio'][ep_key(i)] = filepath
                        else:
                            logger.error(red(f"Error: prefix differs from edition {tmp.group(1)} vs {folder}"))

            # Add to the list of available editions
            available_editions.append(edition_name)

    # Get directory path
    if not database_path.is_dir():
        sys.exit(red(f"Error: parse_editions: {database_path} is not a valid directory"))
    logger.debug(lightcyan("Discard editions: ") + f", ".join(db_common['editions']['discard']))

    # Remove editions that should not be parsed
    for k_ed in db_common['editions']['discard']:
        try:
            available_editions.remove(k_ed)
            del db_editions[k_ed]
        except:
            pass

    # Consolidate editions
    db_editions['available'] = []
    for k_ed in available_editions:
        edition = db_editions[k_ed]

        if len(edition['inputs']['video']) == 0 and len(edition['inputs']['audio']) == 0:
            del db_editions[k_ed]
            # print(f"warning: {__name__}: remove edition {k_ed}")
            continue

        db_editions['available'].append(k_ed)

    logger.debug(lightcyan("Available editions: ") + f", ".join(db_editions['available']))
