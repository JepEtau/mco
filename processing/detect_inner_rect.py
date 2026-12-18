from __future__ import annotations
from pathlib import Path
from pprint import pprint
import cv2
import numpy as np

from hytils import red, yellow
from utils.logger import main_logger as logger
from .brightness_contrast import auto_levels_gray
from denc import (
    np_to_uint8,
    write_image,
)

from typing import TYPE_CHECKING, Literal
if TYPE_CHECKING:
    from parsers import DetectInnerRectParams

PADDING: int  = 24
OutlierMethod = Literal["none", "percentile", "mad"]


DEBUG_DIR = Path("N:\\gray")



def show_image(img, img_name:str='', ratio:float=1.0):
    window_name = 'image' if img_name == '' else img_name
    cv2.namedWindow(window_name)
    if ratio != 1:
        _img = cv2.resize(img.copy(), (0, 0), fx=ratio,fy=ratio) if img.shape[0] > 800 else img.copy()
    else:
        _img = img.copy()
    cv2.moveWindow(window_name, 100, 100)
    cv2.imshow(window_name, _img)
    cv2.waitKey(0)
    cv2.destroyAllWindows()


def _get_coordinates(coordinates: np.ndarray) -> tuple[int, int]:
    threshold = (max(coordinates) - min(coordinates)) / 2
    return (
        max(coordinates[coordinates < threshold]),
        min(coordinates[coordinates > threshold])
    )




def detect_inner_rect(
    img: np.ndarray,
    params: DetectInnerRectParams,
    do_output_img: bool = False,
    index: int = 0,
    debug: bool = False,
) -> tuple[np.ndarray, np.ndarray | None]:
    """Returns ((x0, x1, y0, y1), overlay_or_None), en coordonnées de l'image d'entrée."""
    img = np_to_uint8(img)
    in_h, in_w = img.shape[:2]
    fallback_coords = np.array(
        (PADDING, in_w - PADDING, PADDING, in_h - PADDING), dtype=np.int32
    )
    border = 2 if params.do_add_borders else 0

    def dbg(name: str, image: np.ndarray) -> None:
        if not debug:
            return
        if image.ndim == 2:
            image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        write_image(DEBUG_DIR / f"{index:03}_{name}.png", image)

    # ---------- Niveaux de gris, luminosité ----------
    gray_img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    valid = None
    if params.stats_on_valid_area or params.do_auto_contrast:
        valid = cv2.compare(gray_img, 0, cv2.CMP_GT)  # 255 si pixel non noir pur

    stats_mask = valid if params.stats_on_valid_area else None
    mean, std = cv2.meanStdDev(gray_img, mask=stats_mask)
    brightness, contrast = float(mean[0, 0]), float(std[0, 0])
    logger.debug(f"{index:03d} brightness: {brightness:.2f}, contrast: {contrast:.2f}")

    if brightness < params.min_brightness:
        logger.warning(f"{index:03d} brightness too low ({brightness:.1f}), fallback")
        return fallback_coords, None

    # ---------- (expérimental) amélioration du contraste ----------
    if params.do_auto_contrast and brightness < params.auto_contrast_below:
        gray_img, alpha, beta = auto_levels_gray(
            gray_img,
            valid,
            params.auto_contrast_clip_percent,
            params.auto_contrast_gain_only,
            params.auto_contrast_max_gain,
        )
        logger.info(
            f"{index:03d} auto contrast: alpha={alpha:.2f} beta={beta:.1f} (brightness was {brightness:.1f})",
        )
        dbg("00_contrast", gray_img)

    # ---------- Bordure pour détecter correctement les limites extérieures ----------
    if border:
        gray_img = cv2.copyMakeBorder(
            gray_img, border, border, border, border,
            borderType=cv2.BORDER_CONSTANT, value=0,
        )

    # ---------- Morphologie, seuillage ----------
    morph_kernel = np.ones((params.morph_kernel, params.morph_kernel), np.uint8)
    gray_img = cv2.morphologyEx(gray_img, cv2.MORPH_OPEN, morph_kernel)
    gray_img = cv2.morphologyEx(gray_img, cv2.MORPH_CLOSE, morph_kernel)

    if params.erode_kernel and params.erode_iterations:
        erode_kernel = np.ones((params.erode_kernel, params.erode_kernel), np.uint8)
        gray_img = cv2.erode(gray_img, erode_kernel, iterations=params.erode_iterations)
    dbg("01_gray", gray_img)

    _, gray_img = cv2.threshold(gray_img, params.threshold_min, 255, cv2.THRESH_BINARY)
    dbg("02_threshold", gray_img)

    # ---------- Contour ----------
    contours, hierarchy = cv2.findContours(
        gray_img, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    if not contours:
        logger.warning(f"{index:03d} no contousr found, fallback")
        return fallback_coords, None

    if params.use_largest_contour:
        inner_contour = max(contours, key=cv2.contourArea)

    else:
        # Premier contour sans suivant ni parent
        inner_contour = next(
            (c for h, c in zip(hierarchy[0], contours) if h[0] == -1 and h[3] == -1),
            None,
        )
        if inner_contour is None:
            logger.warning(f"{index:03d} no matching contour, fallback")
            return fallback_coords, None

    if debug:
        dbg_img = cv2.cvtColor(gray_img, cv2.COLOR_GRAY2BGR)
        cv2.drawContours(dbg_img, contours, -1, (0, 255, 0), 2)
        bx, by, bw, bh = cv2.boundingRect(inner_contour)
        cv2.rectangle(dbg_img, (bx, by), (bx + bw, by + bh), (0, 0, 255), 1)
        dbg("03_contours", dbg_img)

    epsilon = 0.1 * cv2.arcLength(inner_contour, True)
    polygon = cv2.approxPolyDP(inner_contour, epsilon, True)

    ox, oy, ow, oh = cv2.boundingRect(inner_contour)
    ox1, oy1 = ox + ow, oy + oh  # coordonnées droite/bas (boundingRect renvoie w, h)

    # ---------- Polygone à plus de 4 points : bounding rect ----------
    if polygon.shape[0] > 4:
        logger.warning(f"{index:03d} polygon has {polygon.shape[0]} points, using outer rect")
        if (
            ox > 3 * PADDING
            or oy > 2 * PADDING
            or ox1 < in_w - 2 * PADDING
            or oy1 < in_h - 2 * PADDING
        ):
            return fallback_coords, None
        return np.array(
            (ox - border, ox1 - border, oy - border, oy1 - border), dtype=np.int32
        ), None

    # ---------- Coordonnées depuis le polygone ----------
    polygon = polygon.reshape((-1, 2))
    try:
        left, right = _get_coordinates(polygon[:, 0])
        top, bottom = _get_coordinates(polygon[:, 1])
    except Exception:
        logger.exception(f"{index:03d} failed getting coordinates, polygon={polygon.tolist()}")
        return fallback_coords, None

    if left - ox > PADDING:
        left = ox
    if ox1 - right > PADDING:
        right = ox1
    if top - oy > PADDING:
        top = oy

    # min crop = padding + border
    if (
        left > 3 * PADDING
        or top > 2 * PADDING
        or right < in_w - 2 * PADDING
        or bottom < in_h - 2 * PADDING
    ):
        logger.debug(f"{index:03d} fallback to {fallback_coords.tolist()}")
        return fallback_coords, None

    coordinates = np.array([left, right, top, bottom], dtype=np.int32) - border
    logger.debug(f"{index:03d} x0, x1, y0, y1: {coordinates.tolist()}")

    # ---------- Overlay ----------
    overlay = None
    if debug or do_output_img:
        x0, x1, y0, y1 = coordinates.tolist()
        overlay = img.copy()
        cv2.rectangle(overlay, (x0, y0), (x1, y1), (0, 255, 0), 1)
        dbg("05_final", overlay)

    return coordinates, overlay if do_output_img else None



def _find_outliers_mad(coords: np.ndarray, k: float, min_mad: float) -> np.ndarray:
    """Masque (N, 4) des valeurs aberrantes *nuisibles* au crop.

    Seul le côté qui augmente le crop compte : x0/y0 trop grands, x1/y1 trop petits.
    Un x0 anormalement petit n'a aucun effet sur max(x0), inutile de le toucher.
    """
    med = np.median(coords, axis=0)
    # 1.4826 : rend la MAD comparable à un écart-type (k=3 ~ "3 sigma")
    mad = np.maximum(1.4826 * np.median(np.abs(coords - med), axis=0), min_mad)
    dev = (coords - med) / mad

    mask = np.zeros(coords.shape, dtype=bool)
    mask[:, [0, 2]] = dev[:, [0, 2]] > k
    mask[:, [1, 3]] = dev[:, [1, 3]] < -k
    return mask



def _replace_with_neighbors(coords: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Remplace les valeurs masquées par interpolation linéaire entre les
    voisines valides les plus proches dans le temps (bords : valeur la plus proche)."""
    out = coords.astype(np.float64)
    idx = np.arange(len(coords))
    for c in range(coords.shape[1]):
        bad = mask[:, c]
        if bad.any():
            out[bad, c] = np.interp(idx[bad], idx[~bad], coords[~bad, c])
    return out



def calculate_autocrop_values(
    coordinates: np.ndarray | list[np.ndarray],   # (N, 4) : x0, x1, y0, y1, dans l'ordre temporel
    in_shape: tuple[int, int],                    # (h, w)
    outlier_method: OutlierMethod = "none",       # "none" = intersection stricte (comportement actuel)
    # --- percentile ---
    outlier_percent: float = 1.0,
    # --- mad ---
    mad_threshold: float = 3.0,
    min_mad: float = 1.0,                         # plancher en px : la MAD vaut souvent 0 sur des entiers
    replace_with_neighbors: bool = True,          # False : on ignore simplement les frames aberrantes
    max_outlier_ratio: float = 0.2,               # au-delà, la détection est jugée peu fiable, on n'y touche pas
) -> list[int]:
    """Renvoie le crop [top, bottom, left, right] commun à toute la vidéo."""
    # int32 : pas de débordement sur in_w - x1
    coords = np.asarray(coordinates, dtype=np.int32)
    if coords.ndim != 2 or coords.shape[1] != 4 or len(coords) == 0:
        raise ValueError(f"coordinates doit être de forme (N, 4), reçu {coords.shape}")
    in_h, in_w = in_shape

    if outlier_method == "percentile":
        q = outlier_percent
        # method="higher"/"lower" : renvoie une valeur du tableau, donc un entier, du côté conservateur
        x0 = int(np.percentile(coords[:, 0], 100 - q, method="higher"))
        x1 = int(np.percentile(coords[:, 1], q, method="lower"))
        y0 = int(np.percentile(coords[:, 2], 100 - q, method="higher"))
        y1 = int(np.percentile(coords[:, 3], q, method="lower"))

    elif outlier_method == "mad":
        mask = _find_outliers_mad(coords, mad_threshold, min_mad)
        ratio = mask.mean(axis=0).max()

        if ratio > max_outlier_ratio:
            logger.warning(
                "%.0f%% de valeurs aberrantes (> %.0f%%) : détection peu fiable, "
                "crop calculé sans correction",
                100 * ratio, 100 * max_outlier_ratio,
            )
            mask[:] = False

        if mask.any():
            bad_frames = np.flatnonzero(mask.any(axis=1))
            logger.info(f"{len(bad_frames)} frame(s) aberrante(s): {bad_frames.tolist()}")
            for i in bad_frames[:20]:
                logger.debug(f"  frame {i:03d}: {coords[i].tolist()} (masque {mask[i].tolist()})")

        if replace_with_neighbors:
            fixed = _replace_with_neighbors(coords, mask)
            # arrondi conservateur (n'agit que sur les valeurs interpolées)
            fixed[:, [0, 2]] = np.ceil(fixed[:, [0, 2]])
            fixed[:, [1, 3]] = np.floor(fixed[:, [1, 3]])
            x0, x1 = int(fixed[:, 0].max()), int(fixed[:, 1].min())
            y0, y1 = int(fixed[:, 2].max()), int(fixed[:, 3].min())
        else:
            f = coords.astype(np.float64)
            f[:, [0, 2]][mask[:, [0, 2]]] = -np.inf
            f[:, [1, 3]][mask[:, [1, 3]]] = np.inf
            x0, x1 = int(f[:, 0].max()), int(f[:, 1].min())
            y0, y1 = int(f[:, 2].max()), int(f[:, 3].min())

    elif outlier_method == "none":
        x0, x1 = int(coords[:, 0].max()), int(coords[:, 1].min())
        y0, y1 = int(coords[:, 2].max()), int(coords[:, 3].min())

    else:
        raise ValueError(f"outlier_method inconnu: {outlier_method!r}")

    if x1 <= x0 or y1 <= y0:
        raise ValueError(f"crop vide: x0={x0}, x1={x1}, y0={y0}, y1={y1}")

    logger.debug("consolidated x0,x1,y0,y1 (%s): %s", outlier_method, (x0, x1, y0, y1))

    # crop: top, bottom, left, right
    return [y0, in_h - y1, x0, in_w - x1]
