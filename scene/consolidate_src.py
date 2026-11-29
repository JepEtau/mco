from __future__ import annotations
from copy import deepcopy
import os
from pprint import pprint
import sys
from typing import OrderedDict
from processing.deint import calc_deint_hash, get_qtgmc_args, get_template_script

from utils.mco_utils import get_scene_cache_dir
from utils.p_print import *
from utils.path_utils import absolute_path, path_split
from utils.media import vcodec_to_extension
from .filters import get_filters

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from utils.mco_types import Scene
from parsers import (
    db,
    Filter,
    TASK_NAMES,
    ProcessingTask,
    VideoSettings,
    TaskName,
    scene_no_str,
    get_ed_to_src_scene,
)
from utils.mco_types import Scene, Inputs


def consolidate_src_scene(
    scene: Scene,
    task_name: TaskName = 'initial',
    watermark: bool = False,
    compare: bool = False,
    target_scene_no: int = -1,
) -> None:
    verbose: bool = False
    if verbose:
        print(lightgreen("Consolidate scene:"))
        print(lightcyan("================================== Scene ======================================="))
        pprint(scene)
        print(lightcyan("-------------------------------------------------------------------------------"))

    scene['task'] = ProcessingTask(name=task_name)

    k_ep = scene['k_ep']
    k_ed = scene['k_ed']
    k_ch = scene['k_ch']

    scene['filters'] = deepcopy(get_filters(scene))

    # Consolidate_scene_filters: add missing filters
    scene_filters = scene['filters']
    for t in TASK_NAMES:
        if t not in scene_filters:
            scene_filters[t] = Filter(task_name=t)
    scene_filters['hr'] = scene_filters['upscale']
    scene_filters['dsr'] = scene_filters['upscale']


    # Deinterlace
    template_script: str = get_template_script(
        k_ep=k_ep,
        k_ed=k_ed
    )
    qtgmc_args: OrderedDict[str, str] = get_qtgmc_args(template_script)
    deint_hashcode, _ = calc_deint_hash(qtgmc_args)
    scene_filters['initial'].hash = deint_hashcode

    if 'dsr' not in scene:
        scene['dsr'] = None


    # Update the scene task
    scene['task'].hash = scene_filters[scene['task'].name].hash

    task_name: TaskName = scene['task'].name
    if watermark:
        sequence: str = scene['filters'][task_name].sequence
        scene['filters'][task_name].sequence = (
            f"{sequence};watermark"
            if sequence
            else "watermark"
        )


    # Inputs
    scene['cache'] = get_scene_cache_dir(scene)
    scene['inputs'] = deepcopy(db[k_ep]['video'][k_ed][k_ch]['inputs'])
    scene_inputs: Inputs = scene['inputs']
    scene_inputs.progressive().cache = db['common']['directories']['cache_progressive']


    # Set the progressive filepath
    basename: str = path_split(scene_inputs.interlaced.filepath)[1]
    vsettings: VideoSettings = db['vsettings']['deinterlace']
    ext: str = vcodec_to_extension[vsettings.codec]
    filename: str = f"{basename}_{deint_hashcode}{ext}"
    progressive_fp: str = os.path.join(
        db['common']['directories']['cache_progressive'],
        filename
    )
    scene_inputs.progressive().filepath = progressive_fp

    # Input video filepath
    if task_name in ('hr', 'upscale'):
        scene['task'].in_video_file = scene_inputs.progressive().filepath


    # Output video settings
    _vsettings_key: TaskName = (
        task_name
        if task_name in ('lr', 'deinterlace', 'initial', 'extract',)
        else 'initial'
    )
    if compare:
        _vsettings_key = 'compare'

    vsettings: VideoSettings = db['vsettings'].get(_vsettings_key, None)
    if vsettings is not None:
        scene['task'].video_settings = deepcopy(vsettings)
        vsettings = scene['task'].video_settings
    else:
        raise ValueError(f"VideoSettings not defined for task: {_vsettings_key}")

    # Output video filename
    if k_ch in ('g_debut', 'g_fin'):
        cache_path: str = db[k_ch]['cache_path']
    else:
        cache_path: str = get_scene_cache_dir(scene, compare=compare)

    if task_name == 'lr':
        if compare:
            basename: str = f"{k_ep}_{k_ch}_{target_scene_no}_{k_ed}_{scene['no']:03}"
        else:
            basename: str = f"{k_ep}_{k_ch}_{scene['no']:03}_{k_ed}"
    else:
        # Use destination scene no
        basename = f"{k_ed}_{k_ep}_{k_ch}_{scene_no_str(scene)}"

    suffix: str = ""
    if task_name != "restored":
        if scene['task'].hash != '':
            suffix = f"_{scene['task'].hash}"

    if task_name not in ('restored', 'extract'):
        suffix += f"_{task_name}"

    ext: str = vcodec_to_extension[vsettings.codec]
    scene['task'].video_file = absolute_path(
        os.path.join(
            cache_path,
            f"{basename}{suffix}{ext}"
        )
    )

    if verbose:
        print(lightgreen("Consolidate scene:"))
        print(lightcyan("=============================== Src Scene ====================================="))
        pprint(scene)
        print(lightcyan("-------------------------------------------------------------------------------"))
        raise
