import gc
import logging
from pprint import pprint
import signal
from hytils import blue, lightcyan
from parsers import (
    parse_database,
    DB,
    Chapter,
    CHAPTERS,
    ep_key,
    ProcessingTask,
    pprint_scene_mapping,
    get_chapter_audio,
    SrcScenes,
    ChapterAudio,
    Scene,
    ChapterVideo,
    parsers_logger,
    OP_ED_CHAPTERS,
    AUDIO_SETTINGS,
)

from scene.consolidate import consolidate_scene
from utils.arg_parser import common_argument_parser, extract_and_validate_args
from video.consolidate_scenes import get_chapter_video


def main():
    # Arguments
    parser = common_argument_parser(
        description="Parse the database",
        add_language=True,
    )

    parser.add_argument(
        "--stats",
        choices=['scene'],
        default='',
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

    # Parse database
    if arguments.debug_parsers:
        parsers_logger.setLevel(logging.DEBUG)

    parse_database(episode=episode, language=language)
    gc.collect()

    k_ep = ep_key(episode)
    chapters: list[Chapter] = CHAPTERS if not chapter else [chapter]
    for k_ch in chapters:
        print(lightcyan(f"\nepisode: {k_ep}, chapter: {k_ch}"))
        ch_video: ChapterVideo = get_chapter_video(k_ep, k_ch)
        ch_audio: ChapterAudio = get_chapter_audio(k_ep, k_ch)
        if ch_audio is None:
            continue
        if ch_video is None:
            continue
        ch_video.task = ProcessingTask(name=task)

        # Walk through target scenes
        scenes: list[Scene] = ch_video.scenes
        target_count = 0
        ref_count: int = 0

        if arguments.verbose:
            if 'effects' in scenes[0]:
                print(blue("  First scene effect:"))
                pprint(scenes[0]['effects'])

            if ch_audio['avsync']:
                print(blue("  First scene AVsync:"), ch_audio['avsync'])

        ch_frame_count: int = 0
        for scene in scenes:
            ch_frame_count += pprint_scene_mapping(scene)

            if 'ref' in scene:
                ref_count += scene['ref']['count']
            target_count += scene['dst']['count']
        print(f"  frame count: {ch_frame_count}")

        if 'ref' not in scene:
            ref_count = 0
            k_ep_or_g = 'ep01' if k_ch in OP_ED_CHAPTERS else k_ep
            _k_ed = (
                'k'
                if AUDIO_SETTINGS.language == 'fr'
                else 'f'
            )
            print(f"  reference: {_k_ed}:{k_ep}:{k_ch} ({k_ep_or_g})")
            if _k_ed in DB[k_ep_or_g]['video']:
                for s in DB[k_ep_or_g]['video'][_k_ed][k_ch].scenes:
                    ref_count += s['count']
            else:
                print("Ignore reference as it has not been parsed")

        if arguments.verbose:
            if 'effects' in scenes[-1]:
                print(blue("  Last scene effect:"))
                pprint(scenes[-1]['effects'])

            if k_ch in OP_ED_CHAPTERS:
                if ch_video['silence']:
                    target_count += ch_video['silence']
            if ch_video['silence']:
                print(blue("  video silence:"), ch_video['silence'])

            print(f"  Reference: {ref_count}")
            print(f"  Audio: {ch_audio['count']}")
            print(f"  Target: {target_count}")
        else:
            print()

        # pprint(ch_video)
        scene_no: int = arguments.scene
        if scene_no != -1:
            print(lightcyan(f"Scene no. {scene_no}"), f"count={scene['dst']['count']}")
            ch_video: ChapterVideo | None = get_chapter_video(k_ep, k_ch)
            if ch_video is None:
                continue

            consolidate_scene(scenes[scene_no], task_name=task)

            # pprint(ch_video)
            pprint(scenes[scene_no])


        if False:
            if k_ch == 'episode':
                for scene in scenes:
                    src_scenes: SrcScenes = scene['src'].scenes()
                    if len(src_scenes) > 1:
                        print(f"{scene['no']:03} -> ", end= "")
                        for s in src_scenes:
                            _k_ed, _k_ep, _k_ch, _no = s['k_ed_ep_ch_no']
                            print(f"{_no}, ", end ="")

                        print()
                    else:
                        s = src_scenes[0]
                        _k_ed, _k_ep, _k_ch, _no = s['k_ed_ep_ch_no']
                        if _k_ed == 'j':
                            print(f"{scene['no']:03} -> {_k_ed}:{_no: 3}")
                        else:
                            print(f"{scene['no']:03} -> {_k_ed}")


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    main()
