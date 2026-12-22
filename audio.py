from __future__ import annotations
import gc
import logging
import signal
from audio import (
    extract_audio_track,
    generate_audio_track,
    get_frame_count_from_audio_file,
)
from hytils import lightgreen, red
from parsers import (
    DB,
    ep_key,
    parsers_logger,
    parse_database,
    credit_chapter_keys,
)
from utils.arg_parser import common_argument_parser, extract_and_validate_args


def main():
    # Arguments
    parser = common_argument_parser(
        description="Generate audio stream",
        add_language=True,
    )

    parser.add_argument(
        "--process",
        "-p",
        choices=['extract', 'generate'],
        default='generate',
        required=False,
        help="Extract or generate the audio track"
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
    force: bool = arguments.force

    if arguments.debug_parsers:
        parsers_logger.setLevel(logging.DEBUG)

    process: str = arguments.process
    print("\t- audio: ", end='')
    if chapter in credit_chapter_keys():
        print(f"\n\t\t{chapter}: ")
    elif chapter != '':
        print("episode: ", end='')
    else:
        print("all: ", end='')

    if process == 'extract':
        print("extract")
    elif process == 'generate':
        print("extract, generate")

    stats = parse_database(episode=episode, language=language)
    gc.collect()

    # Process
    if chapter in credit_chapter_keys():
        if process == 'extract':
            extract_audio_track(
                DB,
                chapter=chapter,
                edition=edition,
                force=force
            )

        elif process == 'generate' and chapter in ('g_debut', 'g_fin'):
            if edition != DB[chapter]['audio']['src']['k_ed']:
                parsers_logger.info(f"Use edition: \'{DB[chapter]['audio']['src']['k_ed']}\'")
            generate_audio_track(
                chapter=chapter,
                force=force
            )

    elif chapter != '':
        # prec, episode, g_asuivre, asuivre, g_doc, doc
        if process == 'extract':
            extract_audio_track(
                episode=episode,
                chapter=chapter,
                edition=edition,
                force=force
            )

        elif process == 'generate':
            generate_audio_track(
                episode=episode,
                force=force
            )

    else:
        # All
        if process == 'extract':
            for _chapter in ('g_debut', 'g_fin'):
                extract_audio_track(
                    edition=edition,
                    force=force
                )

            extract_audio_track(
                episode=episode,
                chapter=_chapter,
                edition=edition,
                force=force
            )

        elif process == 'generate':
            for _chapter in ('g_debut', 'g_fin'):
                generate_audio_track(
                    episode=_chapter,
                    force=force
                )

            generate_audio_track(
                episode=episode,
                force=force
            )

    # Verify generated audio file
    if arguments.stats:
        _episode = ep_key(episode) if episode and chapter not in ('g_debut', 'g_fin') else None
        _chapter = chapter if _episode is not None else chapter
        print(f"\nVerify generated audio file: {_episode}:{_chapter}")
        frame_count = get_frame_count_from_audio_file(episode=_episode, chapter=_chapter)

        if _episode is not None:
            video_count, audio_count = stats[_episode]
        else:
            video_count, audio_count = stats[_chapter]

        if audio_count != frame_count or audio_count != video_count:
            print(red("Error: audio file is not valid. It will be impossible to merge audio and video tracks"))
        else:
            print(lightgreen("Audio file is valid"))


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
