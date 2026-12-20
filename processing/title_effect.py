import cv2
from functools import lru_cache
import numpy as np
from pathlib import Path

from hytils import yellow
from nn_inference.resource_mgr import McoFrame
from utils.mco_types import Scene

from parsers import (
    DB,
    Effect,
    DIRECTORIES,
)

from denc import (
    np_to_float32,
    load_image_fp32,
    np_to_uint16,
    np_to_uint8
)


# Specific to g_debut: scene 2 and 14


@lru_cache(maxsize=2)
def _load_title(filepath: Path) -> tuple[np.ndarray, np.ndarray]:
    """Retourne (titre RGBA initial, version prémultipliée), en lecture seule."""
    title = cv2.cvtColor(load_image_fp32(filepath), cv2.COLOR_BGRA2RGBA)
    premult = title.copy()
    premult[..., :3] *= premult[..., 3:]
    title.setflags(write=False)
    premult.setflags(write=False)
    return title, premult



def apply_title_effect(
    frame: McoFrame,
    effect: Effect,
    out_f_no: int,
    out_i: int,
    debug: bool = False
) -> np.ndarray:
    start_no: int = effect.start

    if out_i >= start_no:
        if debug:
            print(yellow(f"{out_i} add title ({out_f_no})"))

        # Input frame = background
        bgd_img = np_to_float32(frame.tensor)
        bgd_h, bgd_w = bgd_img.shape[:2]
        if debug:
            print(f"    bgd shape: {bgd_img.shape}")

        # Title = overlay
        initial_title_img, premult = _load_title(
            DIRECTORIES.images / f"title_{DB['common']['settings']['language']}.png"
        )
        title_h, title_w = initial_title_img.shape[:2]
        if debug:
            print(f"    initial_title_img: {initial_title_img.shape}")

        i = out_i - start_no
        start_factor: float = effect.zoom_factor
        end_factor: float = effect.extra_param

        step: float = min(1., float(i / effect.loop))
        factor: float = (
            start_factor * (1 - step) + end_factor * step
        )
        if debug:
            print(f"    iteration no. {i}, factor={factor:.3f}")

        scene: Scene = frame.scene
        if scene['task'].name in ('lr', 'sim_lr'):
            factor /= 2

        overlay_h, overlay_w = int(factor * title_h), int(factor * title_w)
        overlay_img = cv2.resize(
            premult, (overlay_w, overlay_h),
            interpolation=cv2.INTER_AREA if factor < 1 else cv2.INTER_CUBIC,
        )


        # Crop if overlay is > background
        if debug:
            print(f"    title_img: out_w, out_h: {overlay_w}, {overlay_h}")
        if overlay_w > bgd_w or overlay_h > bgd_h:
            top = max(0, int((overlay_h - bgd_h) / 2))
            left = max(0, int((overlay_w - bgd_w) / 2))
            overlay_img = np.ascontiguousarray(
                overlay_img[
                    top : top + bgd_h,
                    left : left + bgd_w,
                    :
                ]
            )
            if debug:
                print(f"    cropped_title: {overlay_img.shape}")

        # Add borders if overlay is < background
        overlay_h, overlay_w = overlay_img.shape[:2]
        if bgd_w > overlay_w or bgd_h > overlay_h:
            top = (bgd_h - overlay_h) // 2
            left = (bgd_w - overlay_w) // 2
            bottom = bgd_h - (overlay_h + top)
            right = bgd_w - (overlay_w + left)

            borders = [top, bottom, left, right]
            if debug:
                print(f"    add borders: {borders}")
            overlay_img: np.ndarray = cv2.copyMakeBorder(
                overlay_img,
                *borders,
                cv2.BORDER_CONSTANT,
                value=0
            )
        if debug:
            print(f"    title_img: {overlay_img.shape}")

        overlay_img = np.clip(overlay_img, 0, 1, out=overlay_img)
        rgb = overlay_img[:,:,:3]
        alpha = overlay_img[:,:,3:]
        # print(f"alpha shape: {alpha.shape}")
        blended: np.ndarray = (
            (1.0 - alpha) * bgd_img + alpha * rgb
        )

        # alpha = np.clip(overlay_img[..., 3:], 0.0, 1.0)
        # rgb = np.clip(overlay_img[..., :3], 0.0, alpha)   # 0 <= rgb <= alpha
        # blended = bgd_img * (1.0 - alpha) + rgb


        if frame.tensor.dtype == np.uint16:
            return np_to_uint16(blended)

        elif frame.tensor.dtype == np.uint8:
            return np_to_uint8(blended)

        else:
            return blended

    return frame.tensor
