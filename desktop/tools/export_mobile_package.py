"""Helper to export ONNX model plus configuration for mobile clients."""
from __future__ import annotations

import json
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from .export_to_onnx import export_to_onnx

__all__ = ["export_mobile_package"]


def export_mobile_package(
    *,
    weights_path: Optional[Path],
    output_dir: Path,
    angle_settings_path: Path,
    action_mapping_path: Path,
    extra_files: Optional[Dict[str, Path]] = None,
    seq_length: int = 33,
    input_size: int = 3,
    hidden_size: int = 64,
    num_layers: int = 2,
    num_classes: Optional[int] = None,
) -> Path:
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    # 如果提供了模型路径，则导出ONNX模型
    if weights_path is not None:
        onnx_path = output_dir / 'lstm_model.onnx'

        export_to_onnx(
            weights_path=weights_path,
            output_path=onnx_path,
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            num_classes=num_classes or _infer_num_classes(action_mapping_path),
            seq_length=seq_length,
            verify=False,
            action_mapping_path=action_mapping_path,
        )

        legacy_dir = output_dir / 'model'
        try:
            legacy_dir.mkdir(exist_ok=True)
            legacy_onnx = legacy_dir / 'lstm_model.onnx'
            shutil.copy2(onnx_path, legacy_onnx)
        except Exception:
            pass
    else:
        # 模型禁用模式，创建一个占位符文件说明不包含LSTM模型
        onnx_path = None

    shutil.copy2(angle_settings_path, output_dir / 'angle_settings.json')
    shutil.copy2(action_mapping_path, output_dir / 'action_mapping.json')

    if extra_files:
        for name, src in extra_files.items():
            dst = output_dir / name
            shutil.copy2(src, dst)

    metadata = {
        'export_time': datetime.utcnow().isoformat() + 'Z',
        'weights_source': str(weights_path.resolve()) if weights_path else None,
        'onnx_model': str(onnx_path.relative_to(output_dir)) if onnx_path else None,
        'onnx_legacy_path': 'model/lstm_model.onnx' if (output_dir / 'model' / 'lstm_model.onnx').exists() else None,
        'angle_only_mode': weights_path is None,  # 标记是否为纯角度计数模式
    }
    with (output_dir / 'metadata.json').open('w', encoding='utf-8') as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    return output_dir


def _infer_num_classes(action_mapping_path: Path) -> int:
    with action_mapping_path.open('r', encoding='utf-8') as f:
        payload = json.load(f)
    mapping = payload.get('action_mapping') or []
    if not mapping:
        raise ValueError('action_mapping.json 中未找到动作映射列表')
    return len(mapping)
