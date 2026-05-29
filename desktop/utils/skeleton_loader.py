"""
Utilities for loading default MediaPipe skeleton landmarks used by the UI.

This module looks for a `skeleton_positions.json` file and falls back to a
hard-coded set of normalized coordinates if the file is not available or
invalid. Keeping the logic here makes it easy to swap out landmark presets
without touching the main window implementation.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Iterable, List


# Normalized fallback landmarks (x, y in [0, 1]).
FALLBACK_LANDMARKS: List[Dict[str, float]] = [
    {"x": 0.240, "y": 0.161, "z": 0.0},  # 0: nose
    {"x": 0.226, "y": 0.117, "z": 0.0},  # 1: right_eye_inner
    {"x": 0.216, "y": 0.114, "z": 0.0},  # 2: right_eye
    {"x": 0.203, "y": 0.117, "z": 0.0},  # 3: right_eye_outer
    {"x": 0.256, "y": 0.118, "z": 0.0},  # 4: left_eye_inner
    {"x": 0.266, "y": 0.117, "z": 0.0},  # 5: left_eye
    {"x": 0.274, "y": 0.117, "z": 0.0},  # 6: left_eye_outer
    {"x": 0.193, "y": 0.157, "z": 0.0},  # 7: right_ear
    {"x": 0.287, "y": 0.157, "z": 0.0},  # 8: left_ear
    {"x": 0.225, "y": 0.196, "z": 0.0},  # 9: mouth_right
    {"x": 0.256, "y": 0.196, "z": 0.0},  # 10: mouth_left
    {"x": 0.169, "y": 0.282, "z": 0.0},  # 11: right_shoulder
    {"x": 0.310, "y": 0.284, "z": 0.0},  # 12: left_shoulder
    {"x": 0.123, "y": 0.369, "z": 0.0},  # 13: right_elbow
    {"x": 0.358, "y": 0.365, "z": 0.0},  # 14: left_elbow
    {"x": 0.074, "y": 0.330, "z": 0.0},  # 15: right_wrist
    {"x": 0.406, "y": 0.329, "z": 0.0},  # 16: left_wrist
    {"x": 0.037, "y": 0.329, "z": 0.0},  # 17: right_pinky
    {"x": 0.443, "y": 0.330, "z": 0.0},  # 18: left_pinky
    {"x": 0.051, "y": 0.269, "z": 0.0},  # 19: right_index
    {"x": 0.429, "y": 0.269, "z": 0.0},  # 20: left_index
    {"x": 0.076, "y": 0.285, "z": 0.0},  # 21: right_thumb
    {"x": 0.404, "y": 0.287, "z": 0.0},  # 22: left_thumb
    {"x": 0.192, "y": 0.514, "z": 0.0},  # 23: right_hip
    {"x": 0.285, "y": 0.509, "z": 0.0},  # 24: left_hip
    {"x": 0.168, "y": 0.663, "z": 0.0},  # 25: right_knee
    {"x": 0.309, "y": 0.664, "z": 0.0},  # 26: left_knee
    {"x": 0.192, "y": 0.830, "z": 0.0},  # 27: right_ankle
    {"x": 0.287, "y": 0.833, "z": 0.0},  # 28: left_ankle
    {"x": 0.205, "y": 0.873, "z": 0.0},  # 29: right_heel
    {"x": 0.273, "y": 0.870, "z": 0.0},  # 30: left_heel
    {"x": 0.159, "y": 0.879, "z": 0.0},  # 31: right_foot_index
    {"x": 0.322, "y": 0.878, "z": 0.0},  # 32: left_foot_index
]


def _candidate_paths() -> Iterable[Path]:
    """Yield unique candidate paths where the JSON file might live."""
    try:
        module_dir = Path(__file__).resolve().parent
    except Exception:
        return []

    project_root = module_dir.parent
    possible = [
        project_root / "skeleton_positions.json",
        module_dir / "skeleton_positions.json",
        Path.cwd() / "skeleton_positions.json",
    ]

    seen = set()
    for raw_path in possible:
        try:
            path = raw_path.resolve()
        except Exception:
            continue
        if path in seen:
            continue
        seen.add(path)
        yield path


def _clone_landmarks(points: List[Dict[str, float]]) -> List[Dict[str, float]]:
    return [
        {
            "x": float(point.get("x", 0.0)),
            "y": float(point.get("y", 0.0)),
            "z": float(point.get("z", 0.0)),
        }
        for point in points
    ]


def load_default_landmarks() -> List[Dict[str, float]]:
    """
    Load normalized landmark coordinates.

    Returns a new list each call so that callers can modify the result
    without affecting the fallback cache.
    """
    for candidate in _candidate_paths():
        if not candidate.exists():
            continue

        try:
            with candidate.open("r", encoding="utf-8") as file_obj:
                data = json.load(file_obj)
        except Exception as exc:
            print(f"[SkeletonLoader] Failed to read {candidate}: {exc}")
            continue

        landmarks = data.get("landmarks")
        if not isinstance(landmarks, list):
            print(f"[SkeletonLoader] Landmark file {candidate} is missing a valid 'landmarks' list.")
            continue

        image_width = data.get("image_width")
        image_height = data.get("image_height")

        parsed: List[Dict[str, float]] = []
        for item in sorted(landmarks, key=lambda entry: entry.get("index", 0)):
            norm_x = item.get("normalized_x")
            norm_y = item.get("normalized_y")

            if (norm_x is None or norm_y is None) and image_width and image_height:
                pixel_x = item.get("pixel_x")
                pixel_y = item.get("pixel_y")
                if norm_x is None and pixel_x is not None:
                    norm_x = float(pixel_x) / float(image_width)
                if norm_y is None and pixel_y is not None:
                    norm_y = float(pixel_y) / float(image_height)

            if norm_x is None or norm_y is None:
                print(f"[SkeletonLoader] Skipping landmark without normalized data: {item}")
                continue

            parsed.append(
                {
                    "x": round(float(norm_x), 3),
                    "y": round(float(norm_y), 3),
                    "z": 0.0,
                }
            )

        if parsed:
            print(f"[SkeletonLoader] Loaded {len(parsed)} landmarks from {candidate}")
            return _clone_landmarks(parsed)

        print(f"[SkeletonLoader] No usable landmarks in {candidate}.")

    print("[SkeletonLoader] Falling back to built-in landmark template.")
    return _clone_landmarks(FALLBACK_LANDMARKS)


# MediaPipe Pose 关节点名称到索引的映射表 (33个关节点)
POSE_LANDMARK_NAMES = {
    "NOSE": 0,
    "LEFT_EYE_INNER": 1,
    "LEFT_EYE": 2,
    "LEFT_EYE_OUTER": 3,
    "RIGHT_EYE_INNER": 4,
    "RIGHT_EYE": 5,
    "RIGHT_EYE_OUTER": 6,
    "LEFT_EAR": 7,
    "RIGHT_EAR": 8,
    "MOUTH_LEFT": 9,
    "MOUTH_RIGHT": 10,
    "LEFT_SHOULDER": 11,
    "RIGHT_SHOULDER": 12,
    "LEFT_ELBOW": 13,
    "RIGHT_ELBOW": 14,
    "LEFT_WRIST": 15,
    "RIGHT_WRIST": 16,
    "LEFT_PINKY": 17,
    "RIGHT_PINKY": 18,
    "LEFT_INDEX": 19,
    "RIGHT_INDEX": 20,
    "LEFT_THUMB": 21,
    "RIGHT_THUMB": 22,
    "LEFT_HIP": 23,
    "RIGHT_HIP": 24,
    "LEFT_KNEE": 25,
    "RIGHT_KNEE": 26,
    "LEFT_ANKLE": 27,
    "RIGHT_ANKLE": 28,
    "LEFT_HEEL": 29,
    "RIGHT_HEEL": 30,
    "LEFT_FOOT_INDEX": 31,
    "RIGHT_FOOT_INDEX": 32,
}


def get_landmark_indices_from_names(joint_names: List[str]) -> List[int]:
    """
    将关节点名称列表转换为索引列表

    参数:
        joint_names: 关节点名称列表，如 ["LEFT_SHOULDER", "LEFT_ELBOW", "LEFT_WRIST"]

    返回:
        关节点索引列表，如 [11, 13, 15]
        如果名称不存在，会跳过该名称并打印警告
    """
    indices = []
    for name in joint_names:
        # 尝试多种格式：原始格式、大写、去空格
        normalized_name = name.strip().upper().replace(" ", "_")

        if normalized_name in POSE_LANDMARK_NAMES:
            indices.append(POSE_LANDMARK_NAMES[normalized_name])
        else:
            print(f"[SkeletonLoader] 警告: 未知的关节点名称 '{name}'")

    return indices


POSE_LANDMARK_INDEX_TO_NAME = {index: name for name, index in POSE_LANDMARK_NAMES.items()}


def get_landmark_names_from_indices(point_indices: List[int]) -> List[str]:
    names = []
    for index in point_indices:
        try:
            point_index = int(index)
        except (TypeError, ValueError):
            continue
        name = POSE_LANDMARK_INDEX_TO_NAME.get(point_index)
        if name:
            names.append(name)
    return names


__all__ = [
    "FALLBACK_LANDMARKS",
    "load_default_landmarks",
    "POSE_LANDMARK_NAMES",
    "POSE_LANDMARK_INDEX_TO_NAME",
    "get_landmark_indices_from_names",
    "get_landmark_names_from_indices",
]
