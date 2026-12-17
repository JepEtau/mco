from pathlib import Path
import cv2
import numpy as np


def generate_black_frame(
    filepath: Path,
    ref_img_fp: Path,
    force: bool = False
) -> None:
    if not filepath.exists() or force:
        img: np.ndarray = cv2.imread(ref_img_fp, cv2.IMREAD_COLOR)
        black_image = np.zeros(img.shape, dtype=img.dtype)
        cv2.imwrite(filepath, black_image)

