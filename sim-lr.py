from argparse import ArgumentParser
import gc
import signal
import sys
from parsers import (
    ep_key,
    parse_database,
    TaskName,
)
from utils.arg_parser import common_argument_parser, extract_and_validate_args
from utils.logger import main_logger as main_logger
from av_merge.combine_av import combine_av_tracks, concatenate_all, generate_episode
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
    force: bool = arguments.force

    if debug:
        main_logger.setLevel("DEBUG")


    # Parse database
    parse_database(episode=episode, language=language, debug=arguments.verbose)
    gc.collect()

    k_ep = ep_key(episode)
    task: TaskName = 'sim_lr'

    generate_lr_scenes(
        episode=k_ep,
        single_chapter=chapter,
        task_name=task,
        force=force,
        simulation=simulate,
        scene_no=scene_no,
        scene_min=scene_min,
        scene_max=scene_max,
        watermark=arguments.watermark,
        debug=debug,
    )

    # Generate the full episode
    if scene_no == -1:
        generate_episode(
            episode=episode,
            chapter=chapter,
            task_name=task,
            force=force,
            simulate=simulate,
        )

    if sys.platform == "win32":
        import winsound
        winsound.Beep(frequency=440, duration=200)

if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
