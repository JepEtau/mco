import logging
import tomllib
from dataclasses import dataclass, field
from typing import Any

from denc import FrameRate, PixFmt, VideoCodec
from hytils import lightcyan

from .logger import logger
from ._types import TASK_NAMES
from .directories import DIRECTORIES
from ._proxy import Slot

VIDEO_SETTINGS: TaskVideoSettings = Slot("VIDEO_SETTINGS")


@dataclass(slots=True)
class ColorSettings:
    colorspace: str = "bt709"
    color_primaries: str = "bt709"
    color_trc: str = "bt709"
    color_range: str = "limited"



def _parse_size(value: str | None) -> tuple[int, int] | None:
    if not value:
        return None
    width, height = map(int, value.lower().split("x"))
    return width, height



@dataclass(slots=True)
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

    def __str__(self) -> str:
        def label(value: object) -> object:
            return getattr(value, "value", value)  # enum -> valeur

        rows: dict[str, object] = {
            "codec": label(self.codec),
            "profile": self.profile,
            "pix_fmt": label(self.pix_fmt),
            "preset": self.preset,
            "crf": self.crf if self.crf >= 0 else "",
            "size": f"{self.size[0]}x{self.size[1]}" if self.size else "",
            "pad": self.pad or "",
            "frame_rate": label(self.frame_rate),
            "codec_options": " ".join(self.codec_options),
            "metadata": ", ".join(f"{k}={v}" for k, v in self.metadata.items()),
        }

        return "\n".join(
            f"        {name:<16}: {value}"
            for name, value in rows.items()
            if value != ""
        )



class TaskVideoSettings(dict[str, VideoSettings]):
    def __str__(self) -> str:
        blocks = [
            f"    {lightcyan(f'[{task}]')}\n{settings}"
            for task, settings in self.items()
        ]
        return "\n".join(blocks)



def _build(section: dict[str, Any], frame_rate: FrameRate) -> VideoSettings:
    return VideoSettings(
        codec=VideoCodec(section["codec"]),
        profile=section.get("profile", ""),
        pix_fmt=PixFmt(section.get("pix_fmt", "yuv420p")),
        preset=section.get("preset", ""),
        crf=section.get("crf", -1),
        size=_parse_size(section.get("size")),
        pad=section.get("pad", 0),
        frame_rate=frame_rate,
        codec_options=list(section.get("codec_options", [])),
    )


def parse_video_settings() -> None:
    with (DIRECTORIES.config / "video_settings.toml").open("rb") as file:
        data = tomllib.load(file)
    frame_rate = data["common"]["frame_rate"]

    VIDEO_SETTINGS._set(
        TaskVideoSettings(
            (task, _build(data[task], frame_rate))
            for task in TASK_NAMES
            if task in data
        )
    )
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug(lightcyan("Video settings:\n") + str(VIDEO_SETTINGS))


