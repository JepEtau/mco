from __future__ import annotations
import cv2
import numpy as np
from processing.resize import (
    PillowResizeAlgorithm,
    pillow_resize,
)
from parsers import (
    TransformationValues,
)


# This node converts an image to a 4:3 frame
# For this node, we ASSUME that this frame,
#   will not have the correct width when resized to the final height
#   has its height > final frame (do not upscale this frame)
#
# This node crops the initial image, resizes it
#   to have a consistent width among all scenes,
#   then a second crop is done and finally,
#   black borders are added (left and right borders)
#
# - Initial image size, eg. 1440x1152
# - Final frame 1440x1080  frame (4:3)
# - The min width of a set of scene calculated to 1350 (example)
#
# 1) Crop the image:
#       to remove dirty borders
#       obtain a clean rectangle, specially when the image has been rotated
# 2) Resize this cropped image:
#       a) keep ratio
#       b) without keeping ratio (see note)
#       c) if fit_to_width is set, then resize to width (1350px)
# 3) Crop the image to obtain a frame of 1350px:
#       a) crop left/right borders if wider than 1350px
#       b) crop top/down borders if this resized image has a width < 1350px (see note)
# 4) Add left and right borders
#
# Note: resizing without keeping the same ratio as the original image is a solution
#       to not crop both top/bottom borders on step 3
#       This can be done if the rartio is not too far from the original ratio
#
# Inputs:
#   - initial image size
#   - values of the 1st crop
#   - the dimension of the resized image
#   - final frame's dimensions





def resize_to_4_3(
    img: np.ndarray,
    transformation: TransformationValues,
) -> np.ndarray:
    """Input image must have its dtype=np.float32
    """
    in_h, in_w = img.shape[:2]

    # (1)
    top, bottom, left, right = transformation.crop
    cropped_img: np.ndarray = np.ascontiguousarray(
        img[top : in_h - bottom, left : in_w - right, :]
    )

    # (2)
    resized_img: np.ndarray = pillow_resize(
        cropped_img,
        transformation.resize_to[0],
        transformation.resize_to[1],
        PillowResizeAlgorithm['bicubic'], # 'hamming' si trop de halos
    )

    # (3)
    crop_2 = transformation.crop_2
    if crop_2 is not None:
        top, bottom, left, right = crop_2
        h, w = resized_img.shape[:2]
        resized_img = np.ascontiguousarray(
            resized_img[top : h - bottom, left : w - right, :]
        )

    # Erroneous geometry: add white borders for debug
    err_borders = transformation.err_borders
    if err_borders is not None:
        resized_img = cv2.copyMakeBorder(
            resized_img,
            top=err_borders[0], bottom=err_borders[1],
            left=err_borders[2], right=err_borders[3],
            borderType=cv2.BORDER_CONSTANT,
            value=[1, 1, 1]
        )

    # (4)
    if any(transformation.borders):
        resized_img = cv2.copyMakeBorder(
            resized_img,
            top=0,
            bottom=0,
            left=transformation.borders[0],
            right=transformation.borders[1],
            borderType=cv2.BORDER_CONSTANT,
            value=[0, 0, 0]
        )

    return resized_img
