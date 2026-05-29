from typing import Iterable, Optional, Sequence

import numpy as np


ANGLE_MODE_NAME = "3点-角度"


def is_invalid_point(point: Sequence[float]) -> bool:
    if point is None or len(point) < 2:
        return True
    return abs(float(point[0])) < 0.001 and abs(float(point[1])) < 0.001


def calculate_three_point_angle(points: Iterable[Sequence[float]]) -> Optional[float]:
    points = list(points)
    if len(points) != 3:
        return None

    a = np.array(points[0], dtype=float)
    b = np.array(points[1], dtype=float)
    c = np.array(points[2], dtype=float)

    if is_invalid_point(a) or is_invalid_point(b) or is_invalid_point(c):
        return None

    if np.linalg.norm(a - b) < 0.01 or np.linalg.norm(b - c) < 0.01:
        return None

    radians = np.arctan2(c[1] - b[1], c[0] - b[0]) - np.arctan2(a[1] - b[1], a[0] - b[0])
    angle = abs(float(radians) * 180.0 / np.pi)
    if angle > 180.0:
        angle = 360.0 - angle
    return angle


def build_angle_measurement(points: Iterable[Sequence[float]]) -> Optional[dict]:
    angle = calculate_three_point_angle(points)
    if angle is None:
        return None
    return {
        "mode": ANGLE_MODE_NAME,
        "value": angle,
        "unit": "°",
        "description": f"角度: {angle:.1f}°",
    }
