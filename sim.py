from argparse import ArgumentParser
import gc
import logging
import signal
import sys
from hytils import lightcyan, red
from parsers import (
    parse_database,
    SHARED_CREDIT_CHAPTERS,
)
from utils.arg_parser import common_argument_parser, extract_and_validate_args
from utils.logger import main_logger as main_logger
from av_merge.combine_av import combine_av_tracks, concatenate_all
from av_merge.chapters import add_chapters
from video.lr_scenes import generate_lr_scenes



def main():
    # Arguments
    parser: ArgumentParser = common_argument_parser(
        description="Generate Low Resolution video",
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
    simulate: bool = arguments.simulate

    if debug:
        main_logger.addHandler(logging.StreamHandler(sys.stdout))
        main_logger.setLevel("DEBUG")


    # Parse database
    parse_database(episode=episode, language=language)
    gc.collect()

    task = 'sim'

    generate_lr_scenes(
        episode=episode,
        single_chapter=chapter,
        task_name=task,
        force=arguments.force,
        simulation=simulate,
        scene_no=scene_no,
        watermark=arguments.watermark,
        debug=debug
    )


    print(lightcyan("Combine audio and video tracks"))
    if chapter in SHARED_CREDIT_CHAPTERS and scene_no == -1:
        print(lightcyan("Combine audio and video tracks:"), chapter)
        combine_av_tracks(
            k_ep=episode,
            k_ch=chapter,
            task=task,
            force=True,
            simulate=simulate
        )

    if chapter == '':
        for k in SHARED_CREDIT_CHAPTERS:
            combine_av_tracks(
                k_ep='',
                k_ch=k,
                task=task,
                force=True,
                simulate=simulate
            )

        combine_av_tracks(
            k_ep=episode,
            k_ch='',
            task=task,
            force=True,
            simulate=simulate
        )

        # Merge video and audio stream from all parts (except g_debut and g_fin)
        concatenate_all(
            k_ep=episode,
            task=task,
            simulate=simulate
        )

        add_chapters(
            k_ep=episode,
            task=task,
            simulate=simulate
        )



if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
