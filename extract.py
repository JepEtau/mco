from argparse import ArgumentParser
import gc
import logging
from pprint import pprint
import signal
import sys
from hytils import red
from parsers import (
    parse_database,
    Chapter,
)
from parsers.episode import parse_episode
from utils.arg_parser import common_argument_parser, extract_and_validate_args
from utils.logger import main_logger as main_logger
from video.extract_scenes import extract_scenes



def main():
    # Arguments
    parser: ArgumentParser = common_argument_parser(
        description="Extract the scene from deinterlaced videos",
        add_language=True
    )

    parser.add_argument(
        "--stats",
        action="store_true",
        required=False,
        help="debug"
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
    edition: str = arguments.edition
    simulate: bool = arguments.simulate

    if debug:
        main_logger.setLevel("DEBUG")

    # Parse database
    parse_database(episode=episode, edition=edition)
    gc.collect()

    parse_episode(k_ed=edition, k_ep=episode)
    extract_scenes(
        episode=episode,
        single_chapter=chapter,
        task_name='extract',
        force=arguments.force,
        simulate=simulate,
        scene_no=scene_no,
        scene_min=scene_min,
        scene_max=scene_max,
        watermark=arguments.watermark,
        edition=edition,
        debug=debug
    )


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
