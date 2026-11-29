import os
from pathlib import Path
import sys
from parsers import (
    db,
    ep_key,
    logger,
)
from utils.p_print import *
from utils.path_utils import absolute_path, get_extension
from .helpers import run_ffmpeg_command
from utils.tools import ffmpeg_exe



def extract_audio_track(
    episode: int | str| None = None,
    chapter: str | None = None,
    edition: str = '',
    force: bool = False
) -> str:
    print("Extracting audio from input files")
    k_ep: str = ep_key(episode)

    if chapter in ('g_debut', 'g_fin'):
        k_src = db[chapter]['audio']['src']['k_ep']
        k_ed = db[chapter]['audio']['src']['k_ed']
    else:
        k_src = k_ep
        k_ed = (
            db[k_src]['audio']['src']['k_ed']
            if edition == ''
            else edition
        )

    logger.debug(lightgreen(f"{__name__}: {k_ed}:{k_src}:{chapter}"))

    # Input audio file
    in_filepath = db['editions'][k_ed]['inputs']['audio'][k_src]
    try:
        in_filepath = db['editions'][k_ed]['inputs']['audio'][k_src]
    except:
        raise(red(f"Missing file: edition {k_ed}, episode {k_src}"))
    if force:
        logger.debug(f"Extract audio stream: {k_ed}:{k_src} from {in_filepath}")

    if not Path(in_filepath).exists():
        sys.exit(f"Error: audio: input file is missing, edition: {k_ed}")

    # Output audio file
    out_directory: str = db['common']['directories']['audio']
    os.makedirs(out_directory, exist_ok=True)

    out_filename: str = f"{k_src}_{k_ed}_audio.{db['common']['settings']['audio_format']}"
    out_filepath = str(Path(out_directory) / out_filename)

    if Path(out_filepath).exists():
        logger.debug("\talready extracted")
        return out_filepath

    extension = get_extension(in_filepath)
    if extension == '.wav' and Path(in_filepath).exists():
        logger.debug(f"\tuse file: {in_filepath}")
        return in_filepath

    else:
        logger.debug(f"\t{in_filepath} -> {out_filepath}")

        # FFmpeg command
        ffmpeg_command: list[str] = [
            ffmpeg_exe,
            "-hide_banner",
            "-loglevel", "warning",
            "-i", in_filepath,
            "-sn",
            "-vn"
        ]

        # AWFULL but necessary to keep 24bit audio for the 'b' edition
        # TODO: do a ffprobe before ?
        if "b_ep" in in_filepath:
            ffmpeg_command.extend(["-c:a", "copy"])

        ffmpeg_command.extend(["-y", out_filepath])

        run_ffmpeg_command(ffmpeg_command)

        return out_filepath

