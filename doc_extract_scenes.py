from argparse import ArgumentParser
import gc
import logging
import signal
import sys
import time

from hytils import cyan, red
from nn_inference.toolbox.upscale_doc import consolidate_initial_doc_scenes
from parsers import (
    Chapter,
    DB,
    ep_key,
    parse_database,
    ChapterVideo,
    parsers_logger,
)
from denc import s_to_sexagesimal
from utils.arg_parser import common_argument_parser, extract_and_validate_args



def main():
    # Arguments
    parser = common_argument_parser(
        description="Extract initial scenes",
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

    # Parse database
    if arguments.debug_parsers:
        parsers_logger.setLevel(logging.DEBUG)


    # Parse database
    parse_database(episode=episode, ignore_av_sync=True, avsync_stats=False)
    gc.collect()

    k_ep = ep_key(episode)
    k_ch: Chapter = chapter
    ch_video: ChapterVideo | None = None
    try:
        ch_video = DB[k_ep]['video']['target'][k_ch]
    except:
        raise ValueError(f"no doc in {k_ep}")

    # Create a file per scene
    start_time: float = time.time()
    consolidate_initial_doc_scenes(
        ch_video,
        force=arguments.force,
        debug=debug
    )

    print(cyan("Elapsed time"), f"{s_to_sexagesimal(time.time() - start_time)}")


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
