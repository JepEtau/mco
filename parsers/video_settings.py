from __future__ import annotations
from configparser import ConfigParser
from dataclasses import dataclass, field
from pprint import pprint
from hytils import darkgrey
from .directories import directories
from ._types import TASK_NAMES
from denc import (
    VideoCodec,
    PixFmt,
    FrameRate,
)


@dataclass
class ColorSettings:
    colorspace: str = 'bt709'
    color_primaries: str = 'bt709'
    color_trc: str = 'bt709'
    color_range: str = 'limited'



@dataclass
class VideoSettings:
    codec: VideoCodec
    profile: str = ""
    pix_fmt: PixFmt = PixFmt.YUV420P10
    preset: str = ""
    crf: int = -1

    size: tuple[int, int] | None = None
    pad: int = 0
    frame_rate: FrameRate = 25

    codec_options: list[str] = field(default_factory=list)
    metadata: dict[str, str] = field(default_factory=dict)



def parse_video_settings(verbose: bool = False) -> None:
    if verbose:
        print(darkgrey("[I] parse_video_settings"))

    # Video settings
    dbvs: dict = {}

    # Parse the file
    config = ConfigParser()
    config.read(directories.config / "video_settings.ini")

    # common
    k_section: str = 'common'
    common_settings = {}
    for option in config.options(k_section):
        v = config.get(k_section, option)
        try:
            common_settings[option] = int(v)
        except:
            common_settings[option] = v

    # For each task...
    for task in TASK_NAMES:
        if task not in config.sections():
            continue

        vsettings = config[task]

        # output video size
        size = vsettings.get('size', None)
        if size is not None:
            size = tuple(map(int, size.split("x")))

        # codec options
        options: str = (
            vsettings
            .get('codec_options', '')
            .replace('\"', '')
            .replace('\n', ' ')
            .replace('  ', ' ')
            .strip()
        )

        # add to the database
        dbvs[task] = VideoSettings(
            codec=VideoCodec(vsettings['codec']),
            codec_options=options.split(' ') if options else [],
            profile=vsettings.get('profile', ""),
            pix_fmt=PixFmt(vsettings.get('pix_fmt', 'yuv420p')),
            preset=vsettings.get('preset', ""),
            crf=int(vsettings.get('crf', "-1")),
            size=size,
            pad=int(vsettings.get('pad', '0')),
            frame_rate=common_settings['frame_rate'],
        )

    return dbvs


task_video_settings: dict[str, VideoSettings] = parse_video_settings()
pprint(task_video_settings)
import sys
sys.exit()
