import cv2
from functools import lru_cache
import numpy as np
from pathlib import Path

from hytils import lightcyan
from nn_inference.resource_mgr import McoFrame

from parsers import (
    Effects,
    DIRECTORIES,
)
from denc import (
    load_image_fp32,
    np_to_float32,
    np_to_uint16,
    np_to_uint8,
)




@lru_cache(maxsize=4)
def _load_overlay_cached(filepath: Path) -> np.ndarray:
    print(lightcyan(f"load image: {filepath}"))
    overlay = load_image_fp32(filepath=filepath)
    overlay.setflags(write=False)
    return overlay



def apply_overlay_effect(
    effects: Effects,
    frame: McoFrame,
    out_i: int,
) -> np.ndarray:
    for effect in effects.get_effects('overlay'):
        # global cached_overlay
        # print(f"[{effect.frame_ref}..{effect.frame_ref + effect.loop}] i = {out_i}")
        if effect.f_ref <= out_i <= effect.f_ref + effect.loop:
            x0: int = effect.extra_param[0]
            overlay_fp: Path = DIRECTORIES.images / effect.extra_param[1]
            overlay: np.ndarray = _load_overlay_cached(overlay_fp)

            # position and overlay use the final coordinates system#
            # -> resize to this resolution (lr task only)
            h, w = frame.tensor.shape[:2]
            sized_img: np.ndarray = None
            if overlay.shape[0] != h:
                sized_img = cv2.resize(
                    np_to_float32(frame.tensor),
                    (1440, 1080),
                    interpolation=cv2.INTER_CUBIC
                )
                sized_img = np.clip(sized_img, 0, 1)
                h, w = sized_img.shape[:2]

            overlay = cv2.copyMakeBorder(
                overlay,
                0, 0, x0, w - (overlay.shape[1] + x0),
                borderType=cv2.BORDER_CONSTANT,
            )

            text = overlay
            bgd = frame.tensor if sized_img is None else sized_img
            rgb_text = text[:,:,:3]
            alpha_text = text[:,:,3:]
            overlayed: np.ndarray = (
                (1.0 - alpha_text) * np_to_float32(bgd) + alpha_text * rgb_text
            )

            if sized_img is not None:
                overlayed = cv2.resize(
                    overlayed,
                    (frame.tensor.shape[1], frame.tensor.shape[0]),
                    interpolation=cv2.INTER_LANCZOS4
                )
            overlayed = np.clip(overlayed, 0, 1)

            if frame.tensor.dtype == np.uint16:
                return np_to_uint16(overlayed)
            elif frame.tensor.dtype == np.uint8:
                return np_to_uint8(overlayed)
            else:
                return overlayed

    return frame.tensor
