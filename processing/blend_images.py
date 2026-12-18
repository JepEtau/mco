import cv2
import numpy as np


def _blend_bgra(
    canvas: np.ndarray,
    layer: np.ndarray,
    xs: int,
    ys: int,
    opacity0: float,
    opacity1: float,
) -> None:
    """In-place "normal" blend of a BGRA layer onto the BGR(A) canvas at (xs, ys).
    The layer alpha channel is multiplied by opacity1.
    """
    h1, w1 = layer.shape[:2]
    is_u8 = layer.dtype == np.uint8

    # Only process the area where the layer is not fully transparent
    # (big win for text: the glyphs cover a small part of the layer)
    if is_u8:
        bx, by, bw, bh = cv2.boundingRect(cv2.extractChannel(layer, 3))
        if bw == 0 or bh == 0:
            return  # fully transparent layer
    else:
        bx, by, bw, bh = 0, 0, w1, h1

    src = layer[by:by + bh, bx:bx + bw]
    roi = canvas[ys + by:ys + by + bh, xs + bx:xs + bx + bw, :3]  # view on canvas

    # Per-pixel source alpha in [0, 1], shape (h, w, 1)
    a_s = src[..., 3:4].astype(np.float32)
    a_s *= opacity1 / (255.0 if is_u8 else 1.0)

    # Same formula as before, now per pixel:
    #   alpha_out = a_s + a_b - a_s * a_b ; weight = a_s / alpha_out
    a_out = a_s + opacity0 - a_s * opacity0
    np.maximum(a_out, 1e-6, out=a_out)  # avoid 0/0 where everything is transparent
    a_s /= a_out  # a_s is now the layer weight

    # out = bg + (fg - bg) * w : one multiply instead of two
    bg = roi.astype(np.float32)
    out = (src[..., :3].astype(np.float32) - bg) * a_s + bg
    if is_u8:
        out += 0.5  # round instead of truncate on cast
    roi[...] = out


def blend_images(
    in_img: np.ndarray,
    layer: np.ndarray,
    opacity0: float,
    opacity1: float,
) -> np.ndarray:
    """Blend `layer` (opacity1), centered, over `in_img` (opacity0) using the
    W3C "normal" blend mode. Both images must share the same dtype.

    `layer` can be BGR (constant opacity) or BGRA (per-pixel alpha, multiplied
    by opacity1). If the layer is larger than the image, the canvas is extended
    with black borders. The input arrays are never modified.
    """
    if in_img.dtype != layer.dtype:
        raise ValueError(f"dtype mismatch: {in_img.dtype} != {layer.dtype}")

    h0, w0 = in_img.shape[:2]
    h1, w1 = layer.shape[:2]

    x0, y0 = int((w0 - w1) / 2), int((h0 - h1) / 2)
    left, top = max(-x0, 0), max(-y0, 0)
    right, bottom = max(x0 + w1 - w0, 0), max(y0 + h1 - h0, 0)

    if left or right or top or bottom:
        canvas = cv2.copyMakeBorder(
            in_img, top, bottom, left, right, cv2.BORDER_CONSTANT, value=0
        )
    else:
        canvas = in_img.copy()

    xs, ys = x0 + left, y0 + top

    # Per-pixel alpha path
    if layer.ndim == 3 and layer.shape[2] == 4:
        _blend_bgra(canvas, layer, xs, ys, opacity0, opacity1)
        return canvas

    # Constant opacity path (BGR layer)
    alpha_out = opacity1 + opacity0 - opacity0 * opacity1
    if alpha_out <= 0.0:
        return canvas
    w_layer = opacity1 / alpha_out
    w_bg = 1.0 - w_layer
    if w_layer <= 0.0:
        return canvas

    roi = canvas[ys:ys + h1, xs:xs + w1]
    if roi.ndim == 3 and layer.ndim == 3:
        roi = roi[..., :layer.shape[2]]

    if w_layer >= 1.0:
        roi[...] = layer
    else:
        roi[...] = cv2.addWeighted(roi, w_bg, layer, w_layer, 0.0)

    return canvas
