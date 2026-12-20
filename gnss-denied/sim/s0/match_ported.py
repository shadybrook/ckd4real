"""Nadir localizer: phase correlation inside a search window, then ECC homography."""

from typing import Optional, Tuple

import cv2
import numpy as np


def degrade_nadir(crop_bgr: np.ndarray, rng: np.random.Generator) -> Tuple[np.ndarray, dict]:
    """Brightness, blur, and a small rotation. The geographic center stays the image center.

    Borders are reflected so the score is not dominated by black triangles from the rotation.
    """
    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
    angle = float(rng.uniform(-2.5, 2.5))
    height, width = gray.shape
    rotation = cv2.getRotationMatrix2D((width / 2.0, height / 2.0), angle, 1.0)
    gray = cv2.warpAffine(
        gray,
        rotation,
        (width, height),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REFLECT,
    )
    sigma = float(rng.uniform(0.8, 1.4))
    gray = cv2.GaussianBlur(gray, (0, 0), sigma)
    gain = float(rng.uniform(0.75, 1.25))
    bias = float(rng.uniform(-12.0, 12.0))
    gray = np.clip(gray.astype(np.float32) * gain + bias, 0, 255).astype(np.uint8)
    return gray, {"rotation_deg": angle, "blur_sigma": sigma, "gain": gain, "bias": bias}


def crop_at(image: np.ndarray, cx: float, cy: float, size: int) -> Optional[np.ndarray]:
    """Axis-aligned crop whose center is the nearest pixel to (cx, cy)."""
    half = size // 2
    x = int(round(cx))
    y = int(round(cy))
    x1, y1 = x - half, y - half
    x2, y2 = x1 + size, y1 + size
    if x1 < 0 or y1 < 0 or x2 > image.shape[1] or y2 > image.shape[0]:
        return None
    return image[y1:y2, x1:x2].copy()


def textured(image: np.ndarray) -> bool:
    """Reject black tile holes and flat water or roof patches."""
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return float(gray.mean()) > 18.0 and float(gray.std()) > 10.0


def _wrap_shift(dx: float, dy: float, width: int, height: int) -> Tuple[float, float]:
    """Fold a circular phase-correlation shift into the image frame."""
    if dx > width / 2:
        dx -= width
    if dx < -width / 2:
        dx += width
    if dy > height / 2:
        dy -= height
    if dy < -height / 2:
        dy += height
    return dx, dy


def phase_match(query: np.ndarray, search: np.ndarray) -> Tuple[float, float, float]:
    """Locate a smaller query inside a search image.

    The query is embedded at the top-left of a canvas the same size as the search
    image. phaseCorrelate then returns the translation from that canvas to the search.
    The returned (dx, dy) is the top-left of the query in the search image.
    """
    query_h, query_w = query.shape[:2]
    search_h, search_w = search.shape[:2]
    # Window only the query, then zero-pad. A window on the full canvas would
    # wipe a template that sits in the corner.
    template = query.astype(np.float32)
    template = template - float(template.mean())
    template *= cv2.createHanningWindow((query_w, query_h), cv2.CV_32F)
    canvas = np.zeros((search_h, search_w), np.float32)
    canvas[:query_h, :query_w] = template
    field = search.astype(np.float32)
    field = field - float(field.mean())
    (dx, dy), response = cv2.phaseCorrelate(canvas, field)
    dx, dy = _wrap_shift(float(dx), float(dy), search_w, search_h)
    return dx, dy, float(response)


def _map_center(warp: np.ndarray, width: int, height: int) -> Tuple[float, float]:
    """Map the query center through an ECC homography or affine warp."""
    cx = width / 2.0
    cy = height / 2.0
    if warp.shape == (3, 3):
        point = warp @ np.array([cx, cy, 1.0], dtype=np.float64)
        if abs(point[2]) < 1e-8:
            return cx, cy
        return float(point[0] / point[2]), float(point[1] / point[2])
    mapped_x = float(warp[0, 0] * cx + warp[0, 1] * cy + warp[0, 2])
    mapped_y = float(warp[1, 0] * cx + warp[1, 1] * cy + warp[1, 2])
    return mapped_x, mapped_y


def refine_ecc(
    query: np.ndarray, search: np.ndarray, left: float, top: float
) -> Tuple[float, float, Optional[float]]:
    """Refine a phase-correlation corner with an ECC homography.

    Returns the refined query-center in search coordinates, and the ECC score.
    """
    query_h, query_w = query.shape[:2]
    x1 = int(round(left))
    y1 = int(round(top))
    if x1 < 1 or y1 < 1 or x1 + query_w >= search.shape[1] or y1 + query_h >= search.shape[0]:
        return left + query_w / 2.0, top + query_h / 2.0, None

    patch = search[y1 : y1 + query_h, x1 : x1 + query_w]
    warp = np.eye(3, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, 1e-4)
    try:
        _score, warp = cv2.findTransformECC(
            query.astype(np.float32),
            patch.astype(np.float32),
            warp,
            cv2.MOTION_HOMOGRAPHY,
            criteria,
            None,
            5,
        )
    except cv2.error:
        return left + query_w / 2.0, top + query_h / 2.0, None

    mapped_x, mapped_y = _map_center(warp, query_w, query_h)
    phase_cx = left + query_w / 2.0
    phase_cy = top + query_h / 2.0
    jump = float(np.hypot(x1 + mapped_x - phase_cx, y1 + mapped_y - phase_cy))
    if jump > 20.0 or not np.isfinite(mapped_x) or not np.isfinite(mapped_y):
        return phase_cx, phase_cy, None
    return x1 + mapped_x, y1 + mapped_y, float(_score)


def normalized_correlation(left: np.ndarray, right: np.ndarray) -> float:
    a = left.astype(np.float32)
    b = right.astype(np.float32)
    a = a - a.mean()
    b = b - b.mean()
    denom = float(np.linalg.norm(a) * np.linalg.norm(b)) + 1e-6
    return float(np.sum(a * b) / denom)


def localize(
    query: np.ndarray,
    search: np.ndarray,
    min_correlation: float = 0.35,
) -> dict:
    """Estimate the query center inside the search image.

    A weak normalized correlation at the locked patch is a miss. The caller keeps
    the motion prior instead of trusting that fix.
    """
    dx, dy, response = phase_match(query, search)
    center_x, center_y, ecc_score = refine_ecc(query, search, dx, dy)
    query_h, query_w = query.shape[:2]
    x1 = int(round(center_x - query_w / 2.0))
    y1 = int(round(center_y - query_h / 2.0))
    correlation = None
    if 0 <= x1 and 0 <= y1 and x1 + query_w <= search.shape[1] and y1 + query_h <= search.shape[0]:
        correlation = normalized_correlation(query, search[y1 : y1 + query_h, x1 : x1 + query_w])
    accepted = correlation is not None and correlation >= min_correlation
    return {
        "center_x": center_x,
        "center_y": center_y,
        "phase_response": response,
        "ecc_score": ecc_score,
        "correlation": correlation,
        "accepted": accepted,
    }


def assert_shift_convention() -> None:
    """Fail fast if phaseCorrelate's shift sign does not match this module."""
    rng = np.random.default_rng(0)
    base = rng.integers(0, 255, size=(180, 220), dtype=np.uint8)
    query = base[40:120, 50:150]
    dx, dy, _response = phase_match(query, base)
    if abs(dx - 50) > 1.5 or abs(dy - 40) > 1.5:
        raise RuntimeError(
            f"phase correlation shift convention is wrong: got ({dx:.2f}, {dy:.2f}), "
            "expected about (50, 40)"
        )
