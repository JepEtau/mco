from argparse import ArgumentParser
import gc
import logging
from pprint import pprint
import signal
import sys
from hytils import red
from parsers import (
    Chapter,
    ep_key,
    parse_database,
    get_dst_scene_nos,
    TaskName,
)
from utils.arg_parser import common_argument_parser, extract_and_validate_args
from utils.logger import main_logger as main_logger
from video.hr_scenes import upscale_scenes
try:
    import winsound
except ImportError:
    pass


def main():
    # Arguments
    parser: ArgumentParser = common_argument_parser(
        description="Generate the HR scenes",
        add_language=True
    )
    parser.add_argument(
        "--ignore_inpaint",
        "-ii",
        action="store_true",
        required=False,
        help="UPSCALE only: ignore inpainting"
    )

    arguments = parser.parse_args()
    (
        episode,
        chapter,
        debug,
        task,
        language,
        scene_no, scene_min, scene_max
    ) = extract_and_validate_args(parser=parser, arguments=arguments)
    verbose: bool = arguments.verbose
    simulate: bool = arguments.simulate

    if arguments.debug:
        main_logger.setLevel("DEBUG")

    # Parse database
    #   use ep01 for generiques if not specified
    if chapter in ('g_doc', 'g_asuivre') and episode in (0, ''):
        episode = 'ep01'

    ep_no_dst: int = episode
    k_ep_dst: str = ep_key(episode)

    k_ch: Chapter = chapter
    k_ep: str = k_ep_dst

    # Parse following/previous chapter
    if chapter in ('prec', 'asuivre'):
        k_ep = ep_key(ep_no_dst + (1 if chapter == 'asuivre' else -1))
        k_ch = 'episode'

    parse_database(episode=k_ep, language=language)
    gc.collect()

    # Parse target list for these chapters
    scene_list: list[int] = []
    if chapter in ('prec', 'asuivre'):
        scene_list = get_dst_scene_nos(
            k_ep_dst=k_ep_dst,
            k_ch_dst=chapter,
            k_ep=k_ep,
            k_ch=k_ch,
            verbose=verbose
        )
        if verbose:
            pprint(scene_list)
        if scene_no != -1:
            scene_no = scene_list[scene_no]

    task: TaskName = 'hr'

    upscale_scenes(
        episode=k_ep,
        single_chapter=k_ch,
        task_name=task,
        force=arguments.force,
        simulation=simulate,
        scene_no=scene_no,
        scene_min=scene_min,
        scene_max=scene_max,
        scene_list=scene_list,
        watermark=False,
        edition=arguments.edition,
        inpaint=not arguments.ignore_inpaint,
        debug=debug,
    )

    if sys.platform == "win32":
        winsound.Beep(frequency=440, duration=200)

if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
