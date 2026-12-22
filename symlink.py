from argparse import ArgumentParser
import gc
import logging
import signal
import sys
from hytils import red
from parsers import (
    parse_database,
    TaskName,
    parsers_logger,
)
from utils.arg_parser import common_argument_parser, extract_and_validate_args
from utils.logger import main_logger
from video.consolidate_scenes import consolidate_scenes



def main():
    # Arguments
    parser: ArgumentParser = common_argument_parser(
        description="Generate episode (final)",
        add_language=True,
    )

    parser.add_argument(
        "--stats",
        action="store_true",
        required=False,
        help="Statistics to find the dimension of the scene for each chapter"
    )

    parser.add_argument(
        "--cg",
        action="store_true",
        required=False,
        help="Create symlinks for color grading"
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

    # Parse database
    if arguments.debug_parsers:
        parsers_logger.setLevel("DEBUG")
    parse_database(episode=episode, language=language)
    gc.collect()

    task: TaskName = 'cg' if arguments.cg else 'final'
    consolidate_scenes(
        episode=episode,
        single_chapter=chapter,
        scene_no=scene_no,
        task=task,
        debug=debug,
        symlink=True
    )



if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
