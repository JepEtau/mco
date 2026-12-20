from decimal import Decimal
from fractions import Fraction
import re
import subprocess
import sys
from pathlib import Path
from av_merge.chapters import add_chapters
from hytils import lightcyan, lightgreen, red
from parsers import (
    DB,
    DIRECTORIES,
    AUDIO_SETTINGS,
    ep_key,
    get_frame_rate,
    TaskName,
    Chapter,
)
from utils.logger import main_logger
from audio import get_audio_frame_count
from utils.mco_types import ChapterVideo
from utils.mco_utils import run_simple_command
from utils.path_utils import makedirs
from video.consolidate_scenes import get_chapter_video
from denc import (
    ffmpeg_exe,
    ffprobe_exe,
)

def get_video_duration(
    filename: str,
    integrity: bool = True
) -> tuple[Decimal, int]:
    fps = get_frame_rate()

    command: list[str] = [ffprobe_exe, "-hide_banner"]
    if integrity:
        command.extend(["-count_frames"])
    command.extend(["-i", filename])

    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT
    )
    stdout: str = ""
    try:
        stdout = result.stdout.decode('utf-8')
    except:
        pass

    duration: Decimal = Decimal()
    frame_count: int = 0
    if integrity:
        if result := re.search(re.compile(r"(File ended prematurely)"), stdout):
            return 0.0, 0

    if result := re.search(
        re.compile(r"Duration: (\d{2}):(\d{2}):(\d{2})\.(\d{2}),"), stdout
    ):
        hours, minutes, seconds, centis = map(int, result.groups())
        total_centis = ((hours * 60 + minutes) * 60 + seconds) * 100 + centis
        duration = Decimal(total_centis) / 100
        frame_count = int(Fraction(total_centis, 100) * fps)

    return duration, frame_count



def combine_av_tracks(
    k_ep: str,
    k_ch: Chapter = '',
    task: TaskName = 'lr',
    force: bool = False,
    simulate: bool = False
):
    k_ep_or_g: str = ''
    if k_ch in ('g_debut', 'g_fin') or k_ep is None:
        k_ep_or_g = k_ch
    else:
        k_ep_or_g = ep_key(k_ep)
    print(lightcyan("Combine audio and video tracks:"), f"{k_ep_or_g}")

    # Output filepath
    cache_path: Path = DB[k_ep_or_g]['cache_path']

    language: str = DB[k_ep_or_g]['audio']['lang']
    language = "" if language == 'fr' else f"_{language}"
    suffix = "" if not task or task == 'final' else f"_{task}"

    audio_video_filepath: str = (
        cache_path / f"{k_ep_or_g}{suffix}{language}.mkv"
        if k_ep_or_g in ('g_debut', 'g_fin')
        else cache_path / f"{k_ep_or_g}_av{suffix}{language}.mkv"
    )

    # Get nb of frames from video stream
    if k_ep_or_g in ('g_debut', 'g_fin'):
        ch_video: ChapterVideo = get_chapter_video(k_ep, k_ch)
        video_fp = ch_video['task'].video_file
    else:
        video_fp = cache_path / "video" / f"{k_ep_or_g}_video{language}.mkv"

    video_frames_count: int = 0
    try:
        if not simulate:
            print(f"  get video frame count: {video_fp}")
            _, video_frames_count = get_video_duration(video_fp, integrity=False)
    except:
        pass

    # Get equivalent nb of frames from audio stream
    audio_dir: Path = DIRECTORIES.cache.audio
    audio_fp =  audio_dir / f"{k_ep_or_g}_audio{language}.{AUDIO_SETTINGS.format}"
    audio_frames_count: int = 0
    try:
        if not simulate:
            audio_frames_count = get_audio_frame_count(k_ep, k_ch)
    except:
        k_ep_or_g: str = f"episode {k_ep}" if not k_ch else k_ch
        raise RuntimeError(f"No valid audio for {k_ep_or_g}")

    print(f"    video: {video_fp}: {video_frames_count}")
    print(f"    audio: {audio_fp}: {audio_frames_count}")
    print(f"    AV file: {audio_video_filepath}")

    # Cannot continue if nb of frames differ
    if audio_frames_count != video_frames_count and not simulate:
        sys.exit(red(f"Error: cannot merge audio and video tracks: nb of frames differs"))

    # Merge Audio and Video tracks
    ffmpeg_command: list[str] = [
        ffmpeg_exe,
        "-hide_banner",
        "-loglevel", "warning",
        "-i", str(video_fp),
        "-i", str(audio_fp),
        "-c:v", "copy",
        "-c:a", "copy",
        "-y", str(audio_video_filepath)
    ]

    main_logger.debug(' '.join(ffmpeg_command))
    if not simulate:
        return run_simple_command(ffmpeg_command)

    return True


def concatenate_all(
    k_ep: str,
    task: TaskName,
    simulate: bool = False
) -> None:
    k_ep: str = ep_key(k_ep)
    print(lightgreen(f"Concatenate all A/V files:"), lightcyan(f"{k_ep}"))

    language = DB[k_ep]['audio']['lang']
    lang_str = "" if language == 'fr' else f"_{language}"

    suffix = "" if task == "" or task == 'final' else f"_{task}"

    cache_directory: Path = DB[k_ep]['cache_path']
    output_filepath = cache_directory / f"{k_ep}_no_chapters{suffix}{lang_str}.mkv"
    main_logger.debug(f"A/V file (without chapters): {output_filepath}")

    # Create concat file
    makedirs(k_ep)
    concat_fp = cache_directory / "concat" / f"{k_ep}.txt"
    concat_file = open(concat_fp, "w")

    p = str(Path(DB['g_debut']['cache_path']) / f"g_debut{suffix}{lang_str}.mkv")
    concat_file.write(f"file \'{p}\' \n")

    p = str(Path(cache_directory) / f"{k_ep}_av{suffix}{lang_str}.mkv")
    concat_file.write(f"file \'{p}\' \n")

    p = str(Path(DB['g_fin']['cache_path']) / f"g_fin{suffix}{lang_str}.mkv")
    concat_file.write(f"file \'{p}\' \n")

    concat_file.close()

    # Concatenate files
    ffmpeg_command: list[str] = [
        ffmpeg_exe,
        "-hide_banner",
        "-loglevel", "error",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_fp),
        "-c", "copy",
        "-y", str(output_filepath)
    ]

    main_logger.debug(' '.join(ffmpeg_command))
    if not simulate:
        run_simple_command(ffmpeg_command)



def generate_episode(
    episode: str,
    chapter: str,
    task_name: TaskName,
    force: bool,
    simulate: bool = False
):
    k_ep = ep_key(episode)

    if chapter in ('g_debut', 'g_fin'):
        combine_av_tracks(
            k_ep=k_ep,
            k_ch=chapter,
            task=task_name,
            force=force,
            simulate=simulate
        )

    # Full generation if no chapter specified
    if not chapter:
        for k_ch in ('g_debut', 'g_fin'):
            combine_av_tracks(
                k_ep='',
                k_ch=k_ch,
                task=task_name,
                force=force,
                simulate=simulate,
            )

        combine_av_tracks(
            k_ep=k_ep,
            k_ch='',
            task=task_name,
            force=force,
            simulate=simulate,
        )

        # Merge video and audio stream from all parts (except g_debut and g_fin)
        concatenate_all(
            k_ep=k_ep,
            task=task_name,
            simulate=simulate,
        )

        add_chapters(
            k_ep=k_ep,
            task=task_name,
            simulate=simulate,
        )

