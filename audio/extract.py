from pathlib import Path
import sys
from hytils import lightgreen, red
from parsers import (
    DB,
    ep_key,
    parsers_logger,
    DIRECTORIES,
    AUDIO_SETTINGS,
    EDITIONS,
    SHARED_CREDIT_CHAPTERS,
    ChapterAudio,
)
from .utils import run_ffmpeg_command
from denc import ffmpeg_exe



def extract_audio_track(
    episode: int | str| None = None,
    chapter: str | None = None,
    edition: str = '',
    force: bool = False
) -> Path:
    k_ep: str = ep_key(episode)
    parsers_logger.info(f"{k_ep}: Extracting audio from input files")

    if chapter in SHARED_CREDIT_CHAPTERS:
        ch_audio: ChapterAudio = DB[chapter]['audio']
        k_src = ch_audio.src.k_ep
        k_ed  = ch_audio.src.k_ed

    else:
        k_src = k_ep
        ch_audio: ChapterAudio = DB[k_src]['audio']
        k_ed = ch_audio.src.k_ed if not edition else edition

    parsers_logger.debug(lightgreen(f"{__name__}: {k_ed}:{k_src}:{chapter}"))

    # Input audio file
    try:
        in_filepath: Path = EDITIONS[k_ed].audio_files[k_src]
    except:
        raise(red(f"Missing file: edition {k_ed}, episode {k_src}"))
    if force:
        parsers_logger.debug(f"Extract audio stream: {k_ed}:{k_src} from {in_filepath}")

    if not in_filepath.exists():
        sys.exit(f"Error: audio: input file is missing, edition: {k_ed}")

    # Output audio file
    out_directory: Path = DIRECTORIES.cache.audio
    out_directory.mkdir(parents=True, exist_ok=True)

    out_filename: str = f"{k_src}_{k_ed}_audio.{AUDIO_SETTINGS.format}"
    out_filepath: Path = out_directory / out_filename

    if out_filepath.exists():
        parsers_logger.debug("\talready extracted")
        return out_filepath

    if in_filepath.suffix == '.wav' and in_filepath.exists():
        parsers_logger.debug(f"\tuse file: {in_filepath}")
        return in_filepath

    else:
        parsers_logger.debug(f"\t{in_filepath} -> {out_filepath}")

        # FFmpeg command
        ffmpeg_command: list[str] = [
            ffmpeg_exe,
            "-hide_banner",
            "-loglevel", "warning",
            "-i", str(in_filepath),
            "-sn",
            "-vn"
        ]

        # AWFULL but necessary to keep 24bit audio for the 'b' edition
        # TODO: do a ffprobe before ?
        if "b_ep" in str(in_filepath):
            ffmpeg_command.extend(["-c:a", "copy"])

        ffmpeg_command.extend(["-y", str(out_filepath)])

        run_ffmpeg_command(ffmpeg_command)

        return out_filepath

