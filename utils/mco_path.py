from pathlib import Path
from typing import Literal
from parsers import Chapter
from parsers import ep_key, db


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

    k = chapter if chapter in ('g_debut', 'g_fin') else k_ep

    directory: Path
    if type == 'video':
        directory = db[k]['cache_path'] / 'video'

    elif type == 'concat':
        directory = db[k]['cache_path'] / "concat"

    else:
        raise ValueError(f"Wrong type: {type}")

    directory.mkdir(parents=True, exist_ok=True)
    return directory
