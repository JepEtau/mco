from pathlib import Path
from typing import Literal
from parsers import (
    Chapter,
    ep_key,
    DB,
    OP_ED_CHAPTERS,
    DIRECTORIES,
)


def makedirs(
    episode,
    chapter: Chapter = '',
    type: Literal['video', 'concat'] = 'video'
) -> Path:
    """ Create a directory that contains all video clips or the concatenation files
    """
    k_ep = ep_key(episode)
    if k_ep in ['ep00', 'ep40']:
        return

    k = chapter if chapter in OP_ED_CHAPTERS else k_ep

    directory: Path
    if type == 'video':
        directory = DIRECTORIES.cache.root / k / 'video'

    elif type == 'concat':
        directory = DIRECTORIES.cache.root / k / "concat"

    else:
        raise ValueError(f"Wrong type: {type}")

    directory.mkdir(parents=True, exist_ok=True)
    return directory
