from argparse import ArgumentParser
import gc
import logging
from pprint import pprint
import signal
from parsers import (
    parse_database,
    parsers_logger,
)
from utils.arg_parser import common_argument_parser, extract_and_validate_args
from utils.logger import main_logger as main_logger
from video.st_scenes import st_scenes



def main():
    # Arguments
    parser: ArgumentParser = common_argument_parser(
        description="Stabilization",
        add_language=True
    )

    parser.add_argument(
        "--scene",
        "-s",
        type=str,
        default='',
        required=False,
        help="scene no. to process. Integer or frame value (e.g. 2450f)"
    )

    parser.add_argument(
        "--force",
        action="store_true",
        required=False,
        help="Overwrite"
    )

    parser.add_argument(
        "--eval",
        "-e",
        action="store_true",
        required=False,
        help="Use to compare before/after stabilization"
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
        parsers_logger.setLevel(logging.DEBUG)
    parse_database(episode=episode, language=arguments.lang)
    gc.collect()

    scene_arg: str = scene_no
    if scene_arg.endswith('f'):
        raise NotImplementedError("scene_arg not yet implemented")
        scene_no = frame_to_scene_no(int(scene_arg[:-1]))
    elif scene_arg != '':
        scene_no: int = int(scene_arg)

    task = 'st'

    st_scenes(
        episode=episode,
        single_chapter=chapter,
        scene_no=scene_no,
        task=task,
        evaluate=arguments.eval,
        force=arguments.force,
        debug=debug,
    )


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
