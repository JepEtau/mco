import os
from pathlib import Path
from pprint import pprint

from denc import (
    ffmpeg_exe,
)

from hytils import darkgrey, lightcyan, lightgrey, red
from parsers import (
    DB,
    AUDIO_SETTINGS,
    SHARED_CREDIT_CHAPTERS,
    ChapterVideo,
    ep_key,
    ProcessingTask,
    Scene,
)

from utils.mco_utils import run_simple_command
from utils.path_utils import makedirs
from utils.logger import main_logger


def concat_scenes(
    episode: str,
    chapter: str,
    ch_video: ChapterVideo,
    force: bool=False,
    simulation: bool=False,
    verbose: bool = False,
) -> None:
    """Generate a concatenate file that lists
        scenes into a single video clips
    """
    if 'scenes' not in ch_video:
        return
    scenes: list[Scene] = ch_video['scenes']
    if not scenes:
        return
    k_ep, k_ch = ep_key(episode), chapter
    try:
        hashcode: str = ch_video['task'].hash
    except:
        pprint(ch_video)
        raise ValueError("concat_scenes")

    main_logger.debug(lightcyan(f"\nConcatenate scenes: {k_ep}:{k_ch}"))

    if k_ch in SHARED_CREDIT_CHAPTERS:
        prefix = f"{k_ch}_video"
        k_ep_or_g = k_ch
    else:
        prefix = f"{k_ep}_{k_ch}"
        k_ep_or_g = k_ep

    language = AUDIO_SETTINGS.language
    lang_str = '' if language == 'fr' else f"_{language}"

    # Folder used to store concat file
    makedirs(episode, chapter, 'concat')

    # Last task is the suffix
    task: ProcessingTask = ch_video['task']
    cache_directory: str = DB[k_ep_or_g]['cache_path']
    suffix = '' if task in ('', 'final') else f"_{task.name}"
    concat_fp: str = ''

    if len(scenes) > 1:
        # Create concat file
        concat_dir = str(
            Path(
                cache_directory,
                "concat"
            )
        )
        os.makedirs(concat_dir, exist_ok=True)
        concat_fp = str(Path(concat_dir) / f"{prefix}_{hashcode}{suffix}.txt")
        concat_file = open(concat_fp, "w")
        for scene in scenes:
            # filepath = scene['path']
            # hash = scene['task'].hash
            # p = filepath.replace('.txt', f"_{hash}{suffix}.mkv")
            # p = p.replace('concat', 'video')
            if 'task' in scene:
                concat_file.write(f"file \'{scene['task'].video_file}\' \n")
            elif verbose:
                print(darkgrey(f"[I] ignore scene no. {scene['no']}"))
        concat_file.close()

        # Output video file
        os.makedirs(str(Path(cache_directory) / "video"), exist_ok=True)
        out_video_fp: str = ch_video['task'].video_file

        # _task_name: str = 'lr' if task.name == 'sim' else task.name
        # vsettings: VideoSettings = db['vsettings'][_task_name]
        # ext: str = vcodec_to_extension[vsettings.codec]
        # raise NotImplementedError
        # out_video_fp: str = str(
        #     Path(cache_directory) /
        #     "video" /
        #     f"{prefix}{suffix}{lang_str}{ext}"
        # )

        # if verbose:
        print(
            lightcyan(f"Concatenate scenes into a single clip:"),
            f"{k_ch}\n  {out_video_fp}"
        )
        main_logger.debug(f"\t{out_video_fp}")
        # Concatenate scenes into a single video
        ffmpeg_command: list[str] = [
            ffmpeg_exe,
            "-hide_banner",
            "-loglevel", "warning",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_fp),
            "-c", "copy",
            "-y", str(out_video_fp)
        ]
        # if verbose:
        print(lightgrey(' '.join(ffmpeg_command)))

        main_logger.debug(' '.join(ffmpeg_command))
        if not simulation:
            success = run_simple_command(command=ffmpeg_command)
            if not success:
                raise RuntimeError(red("Failed to conactenate scenes"))
    else:
        concat_fp = cache_directory / "concat" / f"{prefix}_{hashcode}{suffix}.txt"
        out_video_fp = cache_directory / "video" / f"{prefix}_{hashcode}{suffix}{lang_str}.mkv"

    # task.video_file = out_video_fp
    task.concat_file = concat_fp


