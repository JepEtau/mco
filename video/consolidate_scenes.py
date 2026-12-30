from pathlib import Path
from pprint import pprint
from hytils import lightcyan, red
from scene.consolidate import consolidate_scene

from parsers import (
    Chapter,
    CHAPTERS,
    ep_key,
    TaskName,
    ProcessingTask,
    pprint_scene_mapping,
    ChGeometryStats,
    get_chapter_video,
    Scene,
    scene_id_str,
    ChapterVideo,
    OP_ED_CHAPTERS,
)



def consolidate_scenes(
    episode: str,
    single_chapter: Chapter,
    scene_no: int = -1,
    task: TaskName = '',
    debug: bool = False,
    symlink: bool = False,
    geometry_stats: bool = False,
    geometry_check: bool = False,
):
    k_ep = ep_key(episode)
    chapters: Chapter = CHAPTERS if single_chapter == '' else [single_chapter]

    if k_ep == '' and single_chapter not in OP_ED_CHAPTERS:
        raise ValueError(red("[E] episode must be set"))

    for k_ch in chapters:

        ch_video: ChapterVideo | None = get_chapter_video(k_ep, k_ch)
        if ch_video is None:
            continue

        ch_video['task'] = ProcessingTask(name=task)
        if debug:
            print(f"\n<<<<<<<<<<<<<<<<<<<<< {k_ch} >>>>>>>>>>>>>>>>>>>>>>>>>>>>>>")
            print(f"scene_no: {scene_no}")


        # Walk through target scenes
        scenes: list[Scene] = ch_video['scenes']
        ch_frame_count: int = 0
        for scene in scenes:
            if scene_no != -1 and scene['no'] != scene_no:
                continue
            ch_frame_count += pprint_scene_mapping(scene)

            # Consolidate this scene
            consolidate_scene(scene, task_name=task)
            scene_id: str = scene_id_str(scene)

            if debug:
                print(lightcyan(f"======================= generate_{task}_scenes: {scene_id} ============================="))
                pprint(scene)
                print(lightcyan("==============================================================================="))

            # Create symbolic links
            if symlink:
                print(lightcyan(f"Create symlink for scene:"), scene_id)

                previous: dict[TaskName, TaskName] = {}
                if task == 'cg':
                    # create symlink for color grading only
                    previous = {
                        'st': 'hr',
                        'tf': 'st',
                        'cg': 'tf',
                    }
                elif task == 'final':
                    previous = {
                        'st': 'hr',
                        'tf': 'st',
                        'cg': 'tf',
                    }

                for tn in previous.keys():
                    if tn not in scene['task'].fallback_in_video_files:
                        continue
                    fp: Path = scene['task'].fallback_in_video_files[tn]
                    if fp.exists() and fp.is_symlink():
                        print(lightcyan(f"remove symlink"), f"{fp}")
                        fp.unlink()

                for tn in previous.keys():
                    if tn not in scene['task'].fallback_in_video_files:
                        continue
                    fp: Path = scene['task'].fallback_in_video_files[tn]
                    print(f"fp: {fp}")
                    if not Path(fp).exists():
                        src_fp: str = scene['task'].fallback_in_video_files[previous[tn]]
                        print(lightcyan(f"create a symlink: "), f"{Path(src_fp).name} <- {Path(fp).name}")
                        if not Path(src_fp).exists():
                            raise FileNotFoundError(red(f"{src_fp}"))
                        fp.symlink_to(src_fp)

        print(f"  frame count: {ch_frame_count}")

        if geometry_stats:
            ch_geometry_stats: ChGeometryStats = ChGeometryStats()
            for scene in scenes:
                ch_geometry_stats.append(scene)
            print(f"chapter width: {ch_video['geometry'].width}")
            print(f"valid scenes: {ch_geometry_stats.valid_scenes()}")
            print(f"erroneous scenes: {ch_geometry_stats.erroneous_scenes()}")
            print(f"undefined scenes: {ch_geometry_stats.undefined_scenes()}")
            print(f"max theoretical width: {ch_geometry_stats.max_width()}")
            print(f"MIN max width: {ch_geometry_stats.min_max_width_scene()}")
            print(f"fit to width: {ch_geometry_stats.fit_to_width_scenes()}")
            print(f"anamorphic: {ch_geometry_stats.anamorphic_scenes()}")


