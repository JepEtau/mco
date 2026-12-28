import subprocess
import sys
import os
from pathlib import Path
import time
from pprint import pprint

from hytils import red
from scene.consolidate import consolidate_scene
from scene.generate_final import generate_final_scene
from utils.mco_types import Scene, ChapterVideo
from utils.mco_utils import is_final_up_to_date, scene_id_str
from utils.media import vcodec_to_extension
from utils.p_print import *
from utils.time_conversions import s_to_sexagesimal
from utils.tools import ffmpeg_exe
from parsers import (
    DB,
    AUDIO_SETTINGS,
    Chapter,
    all_chapter_keys,
    calc_hash,
    ep_key,
    TaskName,
    ProcessingTask,
    pprint_scene_mapping,
    VideoSettings,
)
from video.consolidate_scenes import get_chapter_video
from .concat_frames import generate_video_concat_file
from .concat_scenes import concat_scenes



def final_scenes(
    k_ep: str,
    single_chapter: Chapter,
    scene_no: int | None = None,
    scene_min: int = -1,
    scene_max: int = -1,
    scene_list: list[int] = [],
    task_name: TaskName = '',
    force: bool = False,
    watermark: bool = False,
    simulate: bool = False,
    debug: bool = False,
    stats: bool = False
):
    k_ep = ep_key(k_ep)
    chapters: Chapter = all_chapter_keys() if single_chapter == '' else [single_chapter]

    if k_ep == '' and single_chapter not in ('g_debut', 'g_fin'):
        raise ValueError(red("[E] episode must be set"))

    start_time_full = time.time()
    for k_ch in chapters:
        hashes_str = ''

        ch_video: ChapterVideo | None = get_chapter_video(k_ep, k_ch)
        if ch_video is None:
            continue

        ch_video['task'] = ProcessingTask(name=task_name)
        if debug:
            print(f"\n<<<<<<<<<<<<<<<<<<<<< {k_ch} >>>>>>>>>>>>>>>>>>>>>>>>>>>>>>")
            print(f"scene_no: {scene_no}")

        # Walk through target scenes
        scenes: list[Scene] = ch_video['scenes']
        for scene in scenes:
            # Discard some scenes
            if scene_no is not None and scene_no != -1 and scene['no'] != scene_no:
                # print(f"skip scene no. {scene['no']}")
                continue
            if scene_min != -1 and scene['no'] < scene_min:
                continue
            if scene_max != -1 and scene['no'] > scene_max:
                continue
            if scene_list and scene['no'] not in scene_list:
                    continue

            start_time = time.time()
            if scene_no != -1 and scene['no'] != scene_no:
                continue
            pprint_scene_mapping(scene)

            # Consolidate this scene
            consolidate_scene(scene, task_name=task_name, watermark=watermark)
            scene_id: str = scene_id_str(scene)

            # Calculate hash for the video
            hashes_str += f",{scene['task'].hash}"

            if debug:
                print(lightcyan(f"======================= generate_{task_name}_scenes: {scene_id} ============================="))
                pprint(scene)
                print(lightcyan("==============================================================================="))

            # if not simulation and not is_up_to_date(scene) or force:
            if is_final_up_to_date(scene, display_msg=True) and not force:
                continue

            result = generate_final_scene(
                scene=scene,
                force=force,
                debug=debug,
                simulate=simulate
            )
            if not result:
                # pprint(db[scene['k_ep']]['video'][scene['k_ed']])
                raise RuntimeError(
                    red(f"Failed processing scene: source: {scene_id}")
                )

            if debug:
                elapsed = time.time() - start_time
                print(purple(
                    f"\t\tscene no. {scene['no']} generated in "
                    f"{s_to_sexagesimal(elapsed)} ({elapsed/scene['dst']['count']:02f}s/f)\n"
                ))

            # if debug:
            #     print(lightcyan("================================== Scene ======================================="))
            #     pprint(scene)
            #     print(lightcyan("==============================================================================="))
                # sys.exit()

        hashcode: str = calc_hash(hashes_str[:-1])
        if k_ch in ('g_debut', 'g_fin'):
            basename: str = f"{k_ch}_{task_name}_{hashcode}"
            cache_path: str = DB[k_ch]['cache_path']
        else:
            basename: str = f"{k_ep}_{k_ch}_{task_name}_{hashcode}"
            cache_path: str = DB[k_ep]['cache_path']

        vsettings: VideoSettings = DB['vsettings']['final']
        ext: str = vcodec_to_extension[vsettings.codec]
        out_video_file: str = str(Path(cache_path) / "video" / f"{basename}{ext}")
        if k_ch == "doc":
            out_video_file = str(
                Path(
                    DIRECTORIES.cache_doc'],
                    k_ep,
                    task_name,
                    f"{basename}{ext}"
                )
            )

        ch_video['task'] = ProcessingTask(
            name=task_name,
            hash=hashcode,
            concat_file=str(Path(cache_path) / "concat" / f"{basename}.txt"),
            video_file=out_video_file,
        )

    print(f"Generated scenes in {time.time() - start_time_full:.03f}s")

    if scene_no != -1:
        print(f"Do not generate the final chapter, reason: scene_no: {scene_no}")
        return


    # For each part, concatenate scenes in a single clip
    for k_ch in chapters:
        ch_video: ChapterVideo = get_chapter_video(k_ep, k_ch)
        if ch_video is None:
            continue
        concat_scenes(
            episode=k_ep,
            chapter=k_ch,
            ch_video=ch_video,
            force=force,
            simulation=simulate
        )


    # Create concatenation files and video files for silences
    do_concatenate_video: bool = bool(single_chapter == '')
    if do_concatenate_video:
        print(lightgreen(f"Concatenate all scenes"))

        # Generate concatenation files which contains all video files
        concat_fp = generate_video_concat_file(
            episode=k_ep,
            chapter=single_chapter,
        )

        # Get language
        language = AUDIO_SETTINGS.language
        lang_str = '' if language == 'fr' else f"_{language}"

        # Concatenate video clips
        vsettings: VideoSettings = DB['vsettings'][task_name]
        ext: str = vcodec_to_extension[vsettings.codec]
        episode_video_filepath = os.path.join(
            DB[k_ep]['cache_path'],
            "video",
            f"{k_ep}_video{lang_str}{ext}"
        )

        # Force concatenation
        print(
            lightgreen(f"\nConcatenate video clips:\n")
            + f"\t{episode_video_filepath}\n"
        )
        ffmpeg_command: list[str] = [
            ffmpeg_exe,
            "-hide_banner",
            "-loglevel", "warning",
            "-f", "concat",
            "-safe", "0",
            "-i", concat_fp,
            "-c", "copy",
            "-y", episode_video_filepath
        ]

        print(' '.join(ffmpeg_command))
        if not simulate:
            sub_process = subprocess.Popen(
                ffmpeg_command,
                stdin=subprocess.PIPE,
                stdout=sys.stdout,
                stderr=subprocess.STDOUT,
            )

            stdout, stderr = sub_process.communicate()
            if stderr is not None:
                for line in stderr.decode('utf-8').split('\n'):
                    print(line)
            if stdout is not None:
                for line in stdout.decode('utf-8').split('\n'):
                    print(line)

    print(f"Total time: {time.time() - start_time_full:.03f}s")



