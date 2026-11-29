from __future__ import annotations
import os
from pathlib import Path
from pprint import pprint
import subprocess
import sys
import time
from warnings import warn
from scene.filters import do_watermark
from utils.mco_types import ChapterVideo, Scene
from utils.media import (
    extract_media_info_mco,
    VideoCodec,
    str_to_video_codec,
    VideoInfo,
)
from utils.p_print import *
from parsers import (
    VideoSettings,
    db,
    task_to_dirname,
    TaskName,
    TASK_NAMES,
    ProcessingTask,
    scene_no_str,
)
from .logger import main_logger




def ffmpeg_metadata(scene: Scene) -> list[str]:
    """Returns a list of params to be added to the FFmpeg
    command line"""
    has_effects: bool = (
        'effects' in scene.keys()
        and scene['effects'].has_effects()
    )
    vsettings: VideoSettings = scene['task'].video_settings

    metadata: list[str] = []
    if str_to_video_codec[vsettings.codec] == VideoCodec.DNXHD:
        metadata.extend(["-map_metadata", "-1"])
        if len(vsettings.metadata.keys()):
            for k, v in vsettings.metadata.items():
                if not k.startswith("comment_"):
                    k = f"comment_{k}"
                metadata.extend(["-metadata", f"{k}={v}"])

    else:
        if not has_effects:
            metadata.extend(["-map_metadata", "-1"])

        if len(vsettings.metadata.keys()):
            metadata.extend(["-movflags", "use_metadata_tags"])
            for k, v in vsettings.metadata.items():
                if k.startswith("comment_"):
                    k = k.replace("comment_", "")
                metadata.extend(["-metadata:s:v:0", f"{k}={v}"])
    return metadata



def scene_id_str(scene: Scene) -> str:
    scene_id: str = (
        f"{scene['dst']['k_ch']}:{scene['no']:03}"
        if scene['dst']['k_ch'] in ('g_debut', 'g_fin')
        else f"{scene['dst']['k_ep']}:{scene['dst']['k_ch']}:{scene['no']:03}"
    )
    return scene_id


def get_fallback_in_video_fp(scene: Scene) -> str:
    task: ProcessingTask = scene['task']
    in_video_fp: str = task.in_video_file
    if not Path(in_video_fp).exists():
        for _task_name in reversed(TASK_NAMES):
            if _task_name not in task.fallback_in_video_files:
                continue
            in_video_fp = task.fallback_in_video_files[_task_name]
            if _task_name == 'hr' or Path(in_video_fp).exists():
                break


def is_up_to_date(scene: Scene, display_msg: bool = False) -> bool:
    task: ProcessingTask = scene['task']

    if TASK_NAMES.index(task.name) <= TASK_NAMES.index('hr'):
        for s in scene['src'].scenes():
            in_video_fp: str = s.in_scene['inputs'].progressive().filepath
            if not Path(in_video_fp).exists():
                raise FileExistsError(red(f"Missing input file: {in_video_fp}"))

    out_video_fp: str = scene['task'].video_file
    check_metdata: bool = True

    # For g_doc patch because it's a pipeline which use
    if (
        scene['dst']['k_ch'] in ('g_doc', 'doc')
        and task.name in ('hr', 'upscale')
        and "mco_doc" in scene['filters'][task.name].sequence
    ):
        check_metdata = False

    if task.name in ('hr', 'upscale') and sys.platform == 'linux':
        check_metdata = False

    if Path(out_video_fp).exists():
        dst_frame_count: int = calculate_scene_frame_count(scene)
        # dst_frame_count = scene['dst']['count']
        print(yellow(f"is_up_to_date: dst frame_count: {dst_frame_count}"))
        out_video_info: VideoInfo | None =  None
        try:
            out_video_info = extract_media_info_mco(out_video_fp)['video']
            print(f"output scene file: {out_video_info['frame_count']}")
            if out_video_info['frame_count'] != dst_frame_count:
                return False
        except:
            return False

        if out_video_info is None:
            return False

        if check_metdata:
            print("is_up_to_date")
            print(out_video_info['metadata'])
            print(task.hash)
            out_hash: str = ""
            try:
                out_hash = out_video_info['metadata']['hash']
            except:
                print(red("no hash in output video"))

            if out_hash != task.hash:
                print(yellow(f"hash differs: {out_hash}, should be {task.hash}"))
                return False

        if display_msg:
            print(lightgreen(f"      already rendered:"), out_video_fp)
        return True

    return False



def is_final_up_to_date(scene: Scene, display_msg: bool = False) -> bool:
    task: ProcessingTask = scene['task']

    if TASK_NAMES.index(task.name) <= TASK_NAMES.index('hr'):
        for s in scene['src'].scenes():
            in_video_fp: str = s.in_scene['inputs'].progressive().filepath
            if not Path(in_video_fp).exists():
                raise FileExistsError(red(f"Missing input file: {in_video_fp}"))
    else:
        in_video_fp: str = task.in_video_file

    # print(lightcyan("input file:"), in_video_fp)
    if not Path(in_video_fp).exists():
        raise FileExistsError(red(f"{in_video_fp}: No such file or directory"))

    out_video_fp: str = task.video_file
    if not Path(out_video_fp).exists():
        if display_msg:
            print(lightgreen(f"        render, reason:"), "output has not been generated yet")
        return False

    if Path(in_video_fp).stat().st_mtime > Path(out_video_fp).stat().st_mtime:
        if display_msg:
            print(lightgreen(f"        render, reason:"), "input is newer")
        return False

    try:
        out_video_info: VideoInfo = extract_media_info_mco(out_video_fp)['video']
    except:
        return False

    main_logger.debug(
        f"{yellow("scene:")} {calculate_scene_frame_count(scene)}, {yellow("rendered:")} {out_video_info['frame_count']}"
    )
    if out_video_info['frame_count'] != calculate_scene_frame_count(scene):
        return False

    main_logger.debug(
        f"out metadata: {out_video_info['metadata']}, task hash: {task.hash}"
    )

    if task.name in ('lr', 'sim', 'upscale', 'hr', 'final'):
        try:
            out_hash: str = out_video_info['metadata']['hash']
        except:
            warn(red("no hash in output video"))
            return False

        if out_hash != task.hash:
            print(yellow(f"final: hash differs: {out_hash}, should be {task.hash}"))
            return False

    if display_msg:
        print(lightgreen(f"        already rendered:"), out_video_fp)
    return True


def get_target_audio(scene: Scene):
    k_ep = scene['dst']['k_ep']
    k_ch = scene['dst']['k_ch']
    if k_ch in ('g_debut', 'g_fin'):
        return db[k_ch]['audio']
    else:
        return db[k_ep]['audio'][k_ch]


def get_target_video(scene: Scene) -> ChapterVideo:
    k_ep = scene['dst']['k_ep']
    k_ch = scene['dst']['k_ch']
    if k_ch in ('g_debut', 'g_fin'):
        return db[k_ch]['video']
    else:
        return db[k_ep]['video']['target'][k_ch]


def is_first_scene(scene: Scene) -> bool:
    return bool(scene is get_target_video(scene)['scenes'][0])


def is_last_scene(scene: Scene) -> bool:
    return bool(scene is get_target_video(scene)['scenes'][-1])


def calculate_scene_frame_count(scene: Scene) -> int:
    count: int = 0
    task_name: TaskName = scene['task'].name

    if task_name == 'initial':
        return scene['count']

    count = scene['dst']['count']
    if task_name in ('lr', 'sim', 'final', 'sim_lr'):
        ch_video: ChapterVideo = get_target_video(scene)

        if scene['dst']['k_ch'] in ('g_asuivre', 'g_doc'):
            count = scene['dst']['count']

        elif is_first_scene(scene):
            # print(lightcyan("first scene, avsync:"), ch_video['avsync'])
            if ch_video['avsync'] != 0:
                raise NotImplementedError("avsync not yet supported")
            count = scene['src'].primary_scene().count

        # Add silence if last scene of a chapter
        elif is_last_scene(scene):
            count += ch_video['silence'] if 'silence' in ch_video else 0

        # specific when using loop for replace
        elif scene['dst']['k_ch'] == 'episode':
            count = scene['src'].frame_count(exclude_loop=False)
            scene['dst']['count'] = count

    elif task_name in ('upscale', 'hr'):
        count = scene['src'].frame_count(exclude_loop=False)

        if scene['dst']['k_ch'] == 'episode':
            scene['dst']['count'] = count

        if is_first_scene(scene):
            if 'effects' in scene:
                effects = scene['effects']
                if e := effects.get_effect('loop_and_fadein'):
                    count += e.loop
                elif e := effects.get_effect('loop'):
                    count += e.loop

        elif is_last_scene(scene):
            # warn(red("calculate_scene_frame_count: debug last scene when in HR"))
            # pprint(scene)
            if 'effects' in scene:
                effects = scene['effects']
                if e := effects.get_effect('loop_and_fadeout'):
                    count += e.loop
                elif e := effects.get_effect('loop'):
                    count += e.loop

    else:
        warn(yellow(f"{task_name} is not used to calculate frame count"))


    print(darkgrey(f"calculate_frame_count: scene no. {scene['no']}, to produce:{count}"))
    # print(f"    when upscaling: {scene['src'].frame_count(exclude_loop=False)}")
    return count




def nested_dict_set(d: dict, o: object, *keys) -> None:
    nested_d = d
    for k in keys:
        if k == keys[-1]:
            break
        if k not in nested_d.keys():
            nested_d[k] = dict()
        nested_d = nested_d[k]
    nested_d[k] = o



def get_cache_path(scene: Scene, compare: bool = False) -> str:
    task_name: TaskName = scene['task'].name
    cache_dir: str = (
        db['common']['directories']['cache']
        if 'dst' not in scene or scene['dst']['k_ch'] != 'doc'
        else db['common']['directories']['cache_doc']
    )
    k_ch_dst: str = scene['dst']['k_ch'] if 'dst' in scene else scene['k_ch']

    # Put all images in a single folder for start/end credits

    if k_ch_dst in ('g_debut', 'g_fin'):
        return str(Path(cache_dir) / k_ch_dst)

    if k_ch_dst in ('g_asuivre', 'g_doc'):
        # if out:
        #     return str(
        #         Path(cache_dir) /
        #         scene['k_ep'] /
        #         k_ch_dst /
        #         f"{scene['no']:03}"
        #     )
        return str(
            Path(cache_dir) /
            (scene['dst']['k_ep'] if 'dst' in scene else scene['k_ep']) /
            k_ch_dst /
            f"{scene['no']:03}"
        )

    if k_ch_dst == 'doc':
        if task_name == 'initial':
            if 'dst' in scene:
                return str(
                    Path(cache_dir) /
                    scene['dst']['k_ep']
                )

            else:
                # Extract doc for scene identification (src scene)
                return str(
                    Path(cache_dir) /
                    scene['k_ep'] /
                    f"ed_{scene['k_ed']}"
                )
        else:
            return str(
                Path(cache_dir) /
                (scene['dst']['k_ep'] if 'dst' in scene else scene['k_ep'])
            )

    # # If last task is geometry, use the dst structure
    # if task_name == 'final':
    #     output_path: str = str(
    #         Path(cache_dir) /
    #         scene['dst']['k_ep'] /
    #         k_ch_dst /
    #         f"{scene['no']:03}"
    #     )

    if task_name in ('initial', 'extract'):
        # Work in the src directory
        output_path = str(
            Path(cache_dir) /
            (scene['dst']['k_ep'] if 'dst' in scene else scene['k_ep']) /
            f"ed_{scene['dst']['k_ed'] if 'dst' in scene else scene['k_ed']}"
        )

    elif task_name == 'lr':
        output_path = str(
            Path(cache_dir) /
            (scene['dst']['k_ep'] if 'dst' in scene else scene['k_ep']) /
            ("lr_compare" if compare else "lr")
        )

    elif task_name == 'upscale':
        # Work in the src directory
        output_path = str(
            Path(cache_dir) /
            (scene['dst']['k_ep'] if 'dst' in scene else scene['k_ep']) /
            task_name /
            f"{scene['no']:03}"
        )

    else:
        # Otherwise, use the src directory
        #  because these frames are used by multiple episodes
        output_path: str = str(
            Path(cache_dir) /
            (scene['dst']['k_ep'] if 'dst' in scene else scene['k_ep'])
        )

    return output_path


def get_dirname(scene: Scene, out: bool = False) -> tuple[str, str]:
    task_name: TaskName = scene['task'].name
    print(red(f"get_dirname: out:{out}, {task_name}"))
    if (
        out
        and task_name == 'lr'
        and not do_watermark(scene)
    ):
        return task_to_dirname['initial'], scene['filters']['initial'].hash

    # Use initial folder as the source
    if (
        task_name == 'lr'
        and not do_watermark(scene)
        or task_name == 'hr'
    ):
        return task_to_dirname['initial'], scene['filters']['initial'].hash


    index: str = 0
    try:
        index = TASK_NAMES.index(task_name)
    except:
        index = 0

    if index < 1:
        dirname = task_to_dirname[TASK_NAMES[0]]
    elif out:
        dirname: str = task_to_dirname[TASK_NAMES[index]]
    else:
        dirname: str = task_to_dirname[TASK_NAMES[index - 1]]

    return dirname, scene['filters'][task_name].hash


def get_out_directory(scene: Scene):
    task_name: TaskName = scene['task'].name
    dirname: str = task_to_dirname[task_name]
    cache_dir: str = db['common']['directories']['cache']
    s_no_str = scene_no_str(scene)

    if (
        scene['task'].name in 'lr'
        and not do_watermark(scene)
    ):
        return str(
            Path(get_cache_path(scene)) /
            task_to_dirname['initial']
        )

    # Put all images in a single folder for 'génériques'
    if scene['k_ch'] in ('g_debut', 'g_fin'):
        return str(Path(cache_dir) / scene['k_ch'] / s_no_str / dirname)

    if scene['k_ch'] in ('g_reportage', 'g_asuivre'):
        output_path = str(
            Path(cache_dir) /
            scene['k_ep'] /
            scene['k_ch'] /
            s_no_str /
            dirname
        )

    if task_name == 'final' or do_watermark(scene):
        output_path = str(
            Path(cache_dir) /
            scene['dst']['k_ep'] /
            scene['dst']['k_ch'] /
            s_no_str /
            dirname
        )

    elif task_name == 'initial':
        # Work in the src directory
        output_path = str(
            Path(cache_dir) /
            scene['k_ep'] /
            scene['k_ch'] /
            s_no_str /
            dirname
        )

    else:
        # Work in the src directory
        raise NotImplementedError(red("changed src no format"))
        _s_no_str = scene_no_str(scene['src'])
        output_path = str(
            Path(cache_dir) /
            scene['k_ep'] /
            scene['k_ch'] /
            _s_no_str /
            dirname
        )
    return output_path



def run_simple_command(command: list[str] | tuple[str]) -> bool:
    start_time: float = time.time()
    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT
    )
    stdout: str = ''
    try:
        stdout = result.stdout.decode('utf-8')
    except:
        pass

    main_logger.debug(f"[V] {command[0]} executed in {time.time() - start_time:.02f}s")
    if stdout:
        print(stdout)

    return True
