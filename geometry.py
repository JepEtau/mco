from argparse import ArgumentParser
import gc
import logging
import signal
import sys
from parsers import parse_database
from utils.arg_parser import common_argument_parser, extract_and_validate_args
from utils.logger import main_logger
from video.consolidate_scenes import consolidate_scenes



def main():
    # Arguments
    parser: ArgumentParser = common_argument_parser(
        description="Generate episode (final)",
        add_language=True,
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

    if arguments.debug:
        main_logger.setLevel("DEBUG")

    # Parse database
    parse_database(episode=episode, language=language)
    gc.collect()


    task = 'final'
    consolidate_scenes(
        episode=episode,
        single_chapter=chapter,
        scene_no=scene_no,
        task=task,
        debug=debug,
        geometry_stats=True,
    )



if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
