from enum import Enum
import os
from pathlib import Path
import numpy as np
from PIL import (
    Image as PilImage,
    ImageDraw,
    ImageFont,
)
from denc import np_to_uint8, np_to_uint16, np_to_float32
from hytils import yellow
from nn_inference.resource_mgr import McoFrame
from scene.src_scene import SrcScene
from utils.mco_types import Scene
from utils.tools import font_dir
from parsers import scene_no_str


_FONT_PATH: tuple[tuple[str]] = (
    (Path("Roboto") / "Roboto-Regular.ttf", Path("Roboto") / "Roboto-Italic.ttf"),
    (Path("Roboto") / "Roboto-Bold.ttf", Path("Roboto") / "Roboto-BoldItalic.ttf")
)


class WatermarkAlignment(Enum):
    LEFT = "left"
    CENTERED = "center"
    RIGHT = "right"



def add_watermark(frame: McoFrame | np.ndarray, no: int) -> np.ndarray | None:
    """Add edition, episode, scene no, frame no
    no is the frame no.
    """

    scene: Scene = frame.scene
    in_img: np.ndarray = frame.tensor
    sno_str = scene_no_str(scene)
    if scene['task'].name in ('initial', 'extract'):
        text: str = f"""{scene['k_ed']}:{scene['k_ep']}:{sno_str}{str(no).rjust(10)}"""
    else:
        try:
            src_scene: Scene = scene['src'].get_src_scene_from_frame_no(no).in_scene
        except:
            if scene['task'].name != 'sim_lr':
                raise
            return in_img
        text: str = f"""{src_scene['k_ed']}:{src_scene['k_ep']}:{sno_str}{str(no).rjust(10)}"""

    height: int = in_img.shape[0]
    font_size: int = 32
    bold: bool = False
    italic: bool = False
    alignment: WatermarkAlignment = WatermarkAlignment.LEFT
    color: tuple[int, int, int] = (0, 240, 0)

    font_path = font_dir / _FONT_PATH[int(bold)][int(italic)]

    lines = text.split("\n")
    line_count, max_line = len(lines), max(lines, key=len)

    # Use a text as reference to get max size
    font = ImageFont.truetype(font_path, size=font_size)

    # bounding box (in pixels): left, top, right, bottom
    bounding_box: tuple[int, int, int, int] = font.getbbox(text)
    h_text = bounding_box[3] - bounding_box[1]
    position_w = 50
    position_h: int = height - h_text - 5

    # Text color
    ink = color

    # Create a PIL image to add text
    pil_image = PilImage.fromarray(np_to_uint8(in_img))
    ImageDraw.Draw(pil_image).text(
        (position_w, position_h),
        text,
        font=font,
        anchor="ls",
        align=alignment.value,
        fill=ink,
    )
    if scene['task'].name in ('initial', 'extract', 'lr'):
        _add_initial_scene_watermak(pil_image=pil_image, scene=scene, no=no)
    if in_img.dtype == np.uint16:
        out_img: np.ndarray = np_to_uint16(np.array(pil_image))
    elif in_img.dtype == np.float32:
        out_img: np.ndarray = np_to_float32(np.array(pil_image))
    else:
        out_img: np.ndarray = np.array(pil_image)

    # Debug
    # print(f"img: {img.shape}, {img.dtype}. Htext={h_text}px position: (50, {position_h})")
    # write_image(frame.out_fp, out_img)

    return out_img



def _add_initial_scene_watermak(pil_image: PilImage.Image, scene: Scene, no: int) -> None:
    sno_str = scene_no_str(scene)

    height: int = pil_image.height

    if scene['task'].name in ('initial', 'extract',):
        text: str = f"{scene['k_ed']}:{scene['k_ep']}:{sno_str} {scene['count']}"
        color: tuple[int, int, int] = (0, 240, 0)

    else:
        # Add destination
        src_scene: Scene = scene['src'].get_src_scene_from_frame_no(no)['scene']
        text: str = f"{sno_str}({scene['src'].frame_count()}) <- {src_scene['k_ed']}:{src_scene['k_ep']}:{src_sno_str}"
        # if scene['dst']['k_ch'] in ('g_debut', 'g_fin'):
        #     text: str = f"{scene['dst']['k_ch']}:{sno_str} {scene['src'].frame_count()}"
        # else:
        #     text: str = f"{scene['dst']['k_ep']}:{scene['dst']['k_ch']}:{sno_str} {scene['src'].frame_count()}"
        # text: str = f"{sno_str} ({scene['src'].frame_count()})"
        color: tuple[int, int, int] = (255, 240, 0)

    font_size: int = 64
    bold: bool = True
    italic: bool = False
    alignment: WatermarkAlignment = WatermarkAlignment.LEFT


    font_path = os.path.join(font_dir, _FONT_PATH[int(bold)][int(italic)])

    lines = text.split("\n")
    line_count, max_line = len(lines), max(lines, key=len)

    # Use a text as reference to get max size
    font = ImageFont.truetype(font_path, size=font_size)

    # bounding box (in pixels): left, top, right, bottom
    bounding_box: tuple[int, int, int, int] = font.getbbox(text)
    h_text = bounding_box[3] - bounding_box[1]
    if scene['task'].name == 'lr':
        position_h: int = (height - h_text) // 2
    else:
        position_h: int = height - h_text - 5

    # Text color
    ink = color

    position_w = 100
    position_h: int = (height - h_text) // 2

    ImageDraw.Draw(pil_image).text(
        (position_w, position_h),
        text,
        font=font,
        anchor="ls",
        align=alignment.value,
        fill=ink,
    )




def add_final_watermark(frame: McoFrame | np.ndarray, no: int) -> np.ndarray | None:
    """Add edition, episode, scene no, frame no
    no is the frame no.
    """

    scene: Scene = frame.scene
    in_img: np.ndarray = frame.img
    h, w = in_img.shape[:2]

    font_size: int = 40
    bold: bool = False
    italic: bool = False
    alignment: WatermarkAlignment = WatermarkAlignment.LEFT
    font_path = os.path.join(font_dir, _FONT_PATH[int(bold)][int(italic)])
    font = ImageFont.truetype(font_path, size=font_size)

    src_text: str = ""
    try:
        src_scene: SrcScene = scene['src'].get_src_scene_from_frame_index(no)
        in_scene: Scene = src_scene.in_scene
        in_no = src_scene.start + no
        in_no = in_scene['replace'].get(in_no, in_no)
        in_k_ed, in_k_ep, in_k_ch, in_scene_no = src_scene.k_ed_ep_ch_no
        src_text = f"{in_k_ed}:{in_k_ep}:{in_scene_no:03}{str(in_no).rjust(6)}"
    except:
        pass

    text = f"{scene['no']:03}:{no:03}"
    pil_mask = PilImage.new("RGBA", (w, h), (0, 0, 0, 0))
    ink: tuple[int, int, int] = (255, 240, 0)
    ImageDraw.Draw(pil_mask).text(
        (300, h - 50),
        src_text,
        font=font,
        anchor="ls",
        align=alignment.value,
        fill=ink,
    )

    ink: tuple[int, int, int] = (0, 240, 0)
    ImageDraw.Draw(pil_mask).text(
        (40, h - 50),
        text,
        font=font,
        anchor="ls",
        align=alignment.value,
        fill=ink,
    )
    watermark = np.array(pil_mask).astype(np.float32) / 255.0
    watermark_rgb = watermark[..., :3]
    watermark_alpha = watermark[..., 3:]
    out_img = in_img * (1 - watermark_alpha) + watermark_rgb * watermark_alpha
    return out_img



