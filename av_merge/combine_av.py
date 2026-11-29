import re
import subprocess
import sys
import os
from pathlib import Path
from pprint import pprint
from parsers import (
    db,
    ep_key,
    get_frame_rate,
    TaskName,
    Chapter,
)
from utils.logger import main_logger
from audio import get_audio_frame_count
from utils.mco_types import ChapterVideo
from utils.mco_utils import run_simple_command
from utils.mco_path import makedirs
from utils.p_print import *
from utils.path_utils import absolute_path
from utils.tools import ffprobe_exe, ffmpeg_exe
from video.consolidate_scenes import get_chapter_video


def get_video_duration(filename: str, integrity: bool = True) -> tuple[float, int]:
    fps = get_frame_rate()

    command: list[str] = [ffprobe_exe, "-hide_banner"]
    if integrity:
        command.extend(["-count_frames"])
    command.extend(["-i", filename])

    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    stdout: str = ''
    try:
        stdout = result.stdout.decode('utf-8')
    except:
        pass

    duration: int = 0
    frame_count: int = 0
    if integrity:
        if (result := re.search(re.compile(r"(File ended prematurely)"), stdout)):
            return 0.0, 0

    if (result := re.search(
        re.compile(r"Duration: ([0-9]{2}):([0-9]{2}):([0-9]{2}).([0-9]{2}),"),
        stdout
    )):
        duration = int(result[1]) * 60
        duration = (duration + int(result[2])) * 60
        duration = (duration + int(result[3])) * 100
        duration += int(result[4])
        frame_count = int(duration * fps / 100)

    return float(duration)/100.0, frame_count



def combine_av_tracks(
    k_ep: str,
    k_ch: Chapter = '',
    task: TaskName='lr',
    force: bool = False,
    simulation: bool = False
):
    k_ep_or_g: str = ''
    if k_ch in ('g_debut', 'g_fin') or k_ep is None:
        k_ep_or_g = k_ch
    else:
        k_ep_or_g = ep_key(k_ep)
    print(lightcyan("Combine audio and video tracks:"), f"{k_ep_or_g}")

    # Output filepath
    cache_path = db[k_ep_or_g]['cache_path']

    language: str = db[k_ep_or_g]['audio']['lang']
    language = '' if language == 'fr' else f"_{language}"
    suffix = '' if task == '' or task == 'final' else f"_{task}"

    audio_video_filepath: str = (
        str(Path(cache_path) / f"{k_ep_or_g}{suffix}{language}.mkv")
        if k_ep_or_g in ('g_debut', 'g_fin')
        else str(Path(cache_path) / f"{k_ep_or_g}_av{suffix}{language}.mkv")
    )

    # if Path(audio_video_filepath).exists() and not force and not simulation:
    #     return

    # Get nb of frames from video stream
    if k_ep_or_g in ('g_debut', 'g_fin'):
        ch_video: ChapterVideo = get_chapter_video(k_ep, k_ch)
        video_fp: str = ch_video['task'].video_file
    else:
        video_fp = str(
            Path(
                cache_path,
                "video",
                f"{k_ep_or_g}_video{language}.mkv"
            )
        )

    video_frames_count: int = 0
    try:
        if not simulation:
            print(f"  get video frame count: {video_fp}")
            _, video_frames_count = get_video_duration(video_fp, integrity=False)
    except:
        pass

    # Get equivalent nb of frames from audio stream
    audio_fp = str(
        Path(
            db['common']['directories']['audio'],
            f"{k_ep_or_g}_audio{language}.{db['common']['settings']['audio_format']}"
        )
    )
    audio_frames_count: int = 0
    try:
        if not simulation:
            audio_frames_count = get_audio_frame_count(k_ep, k_ch)
    except:
        k_ep_or_g: str = f"episode {k_ep}" if k_ch == '' else k_ch
        raise RuntimeError(f"No valid audio for {k_ep_or_g}")

    print(f"  video: {video_fp}: {video_frames_count}")
    print(f"  audio: {audio_fp}: {audio_frames_count}")
    print(f"  AV file: {audio_video_filepath}")

    # Cannot continue if nb of frames differ
    if audio_frames_count != video_frames_count and not simulation:
        sys.exit(red(f"Error: cannot merge audio and video tracks: nb of frames differs"))

    # Merge Audio and Video tracks
    ffmpeg_command: list[str] = [
        ffmpeg_exe,
        "-hide_banner",
        "-loglevel", "warning",
        "-i", video_fp,
        "-i", audio_fp,
        "-c:v", "copy",
        "-c:a", "copy",
        "-y", audio_video_filepath
    ]

    main_logger.debug(' '.join(ffmpeg_command))
    if not simulation:
        return run_simple_command(ffmpeg_command)

    return True


def concatenate_all(
    k_ep: str,
    task: TaskName,
    simulation: bool = False
) -> None:
    k_ep: str = ep_key(k_ep)
    print(lightgreen(f"Concatenate all A/V files:"), lightcyan(f"{k_ep}"))

    language = db[k_ep]['audio']['lang']
    lang_str = '' if language == 'fr' else f"_{language}"

    suffix = '' if task == '' or task == 'final' else f"_{task}"

    cache_directory = db[k_ep]['cache_path']
    output_filename = f"{k_ep}_no_chapters{suffix}{lang_str}.mkv"
    output_filepath = str(Path(cache_directory) / output_filename)
    main_logger.debug(f"A/V file (without chapters): {output_filepath}")

    # Create concat file
    makedirs(k_ep)
    concat_fp: str = absolute_path(
        Path(
            cache_directory,
            "concat",
            f"{k_ep}.txt"
        )
    )
    concat_file = open(concat_fp, "w")

    p = str(Path(db['g_debut']['cache_path']) / f"g_debut{suffix}{lang_str}.mkv")
    concat_file.write(f"file \'{p}\' \n")

    p = str(Path(cache_directory) / f"{k_ep}_av{suffix}{lang_str}.mkv")
    concat_file.write(f"file \'{p}\' \n")

    p = str(Path(db['g_fin']['cache_path']) / f"g_fin{suffix}{lang_str}.mkv")
    concat_file.write(f"file \'{p}\' \n")

    concat_file.close()

    # Concatenate files
    ffmpeg_command: list[str] = [
        ffmpeg_exe,
        "-hide_banner",
        "-loglevel", "error",
        "-f", "concat",
        "-safe", "0",
        "-i", concat_fp,
        "-c", "copy",
        "-y", output_filepath
    ]

    main_logger.debug(' '.join(ffmpeg_command))
    if not simulation:
        run_simple_command(ffmpeg_command)





