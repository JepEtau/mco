
import cv2
import numpy as np




def _build_lut(alpha: float, beta: float) -> np.ndarray:
    x = np.arange(256, dtype=np.float32)
    return np.clip(np.rint(x * alpha + beta), 0, 255).astype(np.uint8)


def auto_levels_gray(
    gray: np.ndarray,
    mask: np.ndarray | None,
    clip_percent: float,
    gain_only: bool,
    max_gain: float,
) -> tuple[np.ndarray, float, float]:
    """Étirement d'histogramme (LUT).
        Renvoie (img, alpha, beta), identité si rien à faire.
    """
    hist = cv2.calcHist([gray], [0], mask, [256], [0, 256]).ravel()
    acc = np.cumsum(hist)
    total = acc[-1]
    if total == 0:
        return gray, 1.0, 0.0

    clip = total * clip_percent / 200.0
    lo = 0 if gain_only else int(np.searchsorted(acc, clip, side="left"))
    hi = int(np.searchsorted(acc, total - clip, side="left"))
    if hi <= lo:
        return gray, 1.0, 0.0

    alpha = min(255.0 / (hi - lo), max_gain)
    beta = -lo * alpha
    if alpha == 1.0 and beta == 0.0:
        return gray, 1.0, 0.0
    return cv2.LUT(gray, _build_lut(alpha, beta)), alpha, beta




