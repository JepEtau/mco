from argparse import ArgumentParser
import gc
import logging
from pathlib import Path
import signal
import sys
from hytils import red
from parsers import (
    Chapter,
    ep_key,
    parse_database,
    TaskName,
    get_chapter_video,
)
from parsers.p_print import pprint_scene_mapping
from scene.consolidate import consolidate_scene
from utils.arg_parser import common_argument_parser, extract_and_validate_args
from utils.logger import main_logger as main_logger
from utils.mco_types import ChapterVideo, Scene
from utils.mco_utils import calculate_scene_frame_count
from utils.media import extract_media_info_mco
try:
    import winsound
except ImportError:
    pass


def main():
    # Arguments
    parser: ArgumentParser = common_argument_parser('Upscale scenes', add_language=True)
    arguments = parser.parse_args()
    (
        episode,
        chapter,
        debug,
        task,
        language,
        scene_no, scene_min, scene_max
    ) = extract_and_validate_args(parser=parser, arguments=arguments)
    edition: str = arguments.edition
    simulate: bool = arguments.simulate

    if arguments.debug:
        main_logger.setLevel("DEBUG")

    # Parse database
    k_ep: str = ep_key(episode)
    k_ch: Chapter = 'episode'

    parse_database(episode=k_ep, language=language)
    gc.collect()

    if not task:
        task = 'cg'


    ch_video: ChapterVideo = get_chapter_video(k_ep, k_ch)
    # Walk through target scenes
    scenes: list[Scene] = ch_video['scenes']
    for scene in scenes:
        pprint_scene_mapping(scene)
        # Consolidate this scene
        consolidate_scene(scene, task_name=task)

        # Out vidoe file
        out_video_fp: Path = scene['task'].video_file
        if not out_video_fp.exists():
            print(red(f"scene no. {scene['no']}: missing file: {out_video_fp}"))
            continue

        out_video_info = extract_media_info_mco(out_video_fp)['video']
        # print(f"output scene file: {out_video_info['frame_count']}")

        dst_frame_count = calculate_scene_frame_count(scene)
        # print(f"  dst scene: {dst_frame_count}")

        if out_video_info['frame_count'] != dst_frame_count:
            print(red(f"scene no. {scene['no']}: wrong duration: {out_video_info['frame_count']}, must be {dst_frame_count}"))


    if sys.platform == "win32":
        winsound.Beep(frequency=440, duration=200)

if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
