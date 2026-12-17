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
from utils.arg_parser import common_argument_parser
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

    if arguments.debug:
        main_logger.addHandler(logging.StreamHandler(sys.stdout))
        main_logger.setLevel("DEBUG")

    episode: int = arguments.episode
    chapter: str = arguments.chapter
    if episode == 0 and chapter == '':
        sys.exit("Error: at least an episode or a chapter shall be specified")

    if episode < 0 or episode > 39:
        sys.exit(red("Episode must be between 1 and 39"))

    if chapter in ('g_debut', 'g_fin'):
        episode = 0
    if episode != 0:
        print(f"Episode: {episode}")
    if chapter != '':
        print(f"Chapter: {chapter}")
    print(f"Language: {arguments.lang}")
    print("Tasks:")
    print("\t- parse database")

    # Parse database
    #   use ep01 for generiques if not specified
    if chapter in ('g_doc', 'g_asuivre') and episode in (0, ''):
        episode = 'ep01'

    k_ch_dst: Chapter = arguments.chapter
    ep_no_dst: int = arguments.episode
    k_ep_dst: str = ep_key(arguments.episode)
    scene_no: int = arguments.scene
    verbose: bool = arguments.debug

    k_ch: Chapter = k_ch_dst
    k_ep: str = k_ep_dst

    # Parse following/previous chapter
    if k_ch_dst in ('prec', 'asuivre'):
        k_ep = ep_key(ep_no_dst + (1 if k_ch_dst == 'asuivre' else -1))
        k_ch = 'episode'

    parse_database(episode=k_ep, lang=arguments.lang)
    gc.collect()

    # Parse target list for these chapters
    scene_list: list[int] = []
    if k_ch_dst in ('prec', 'asuivre'):
        scene_list = get_dst_scene_nos(
            k_ep_dst=k_ep_dst,
            k_ch_dst=k_ch_dst,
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
        simulation=arguments.simulate,
        scene_no=scene_no,
        scene_min=arguments.scene_min,
        scene_max=arguments.scene_max,
        scene_list=scene_list,
        watermark=False,
        edition=arguments.edition,
        inpaint=not arguments.ignore_inpaint,
        debug=arguments.debug,
    )

    if sys.platform == "win32":
        winsound.Beep(frequency=440, duration=200)

if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
