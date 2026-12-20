from argparse import ArgumentParser
import gc
import signal
from parsers import (
    parse_database,
    ep_key,
    TaskName,
)
from utils.arg_parser import common_argument_parser, extract_and_validate_args
from utils.logger import main_logger
from av_merge.combine_av import generate_episode
from video.final_scenes import final_scenes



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
    simulate: bool = arguments.simulate
    force: bool = arguments.force

    if debug:
        main_logger.setLevel("DEBUG")

    k_ep = "ep00" if episode == 0 else ep_key(episode)

    # Parse database
    parse_database(episode=k_ep, language=language)
    gc.collect()

    task_name: TaskName = 'final'
    final_scenes(
        k_ep=k_ep,
        single_chapter=chapter,
        scene_no=scene_no,
        scene_min=scene_min,
        scene_max=scene_max,
        scene_list=[],
        task_name=task_name,
        watermark=arguments.watermark,
        force=force,
        simulate=simulate,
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



if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
