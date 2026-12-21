from __future__ import annotations
from copy import deepcopy
from pprint import pprint
import sys
from hytils import orange, red, yellow
from parsers import (
    DB,
    scene_key,
)
from typing import TYPE_CHECKING
import warnings
if TYPE_CHECKING:
    from utils.mco_types import Scene, ChapterVideo
    from parsers import (
        Filter,
        VideoSettings,
    )


def clean_fcomplex(line: str) -> str:
    cleaned: str = line
    for c in ('\\', '\"', ' ', '\r', '\n'):
        cleaned = cleaned.replace(c, '')
    return cleaned.strip()



def get_ffmpeg_pad_filter(scene: Scene) -> str:
    if scene['dst']['k_ch'] == 'g_doc':
        return ""

    vsettings: VideoSettings = scene['task'].video_settings
    # color_conv: str = "scale=in_color_matrix=bt601:out_color_matrix=bt709:flags=full_chroma_int+accurate_rnd"

    if vsettings.pad != 0:
        pad: int = vsettings.pad
        pad_filter: str = f"pad=w=iw+{2*pad}:h={2*pad}+ih:x={pad}:y={pad}:color=black"
        return f"{pad_filter}"

    return ""


def do_watermark(scene: Scene) -> bool:
    return bool('watermark' in scene['filters'][scene['task'].name].sequence)






def patch_filters_for_ccor_(scene_filters: Filter) -> Filter:
    # Loop until non FFmpeg filter found

    for i, step in enumerate(scene_filters.steps):
        if not isinstance(step, list | tuple):
            continue
        name, params = step
        if name == "ccorr":
            delta = int(params)
            if delta < 0:
                scene_filters.steps[i] = (name, str(i + int(params)))
            if delta == 0:
                raise ValueError(red("[E] not a valid color correction step no. or delta"))
    return scene_filters
