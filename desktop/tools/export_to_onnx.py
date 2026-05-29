"""Export the trained LSTM action classifier to ONNX."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Optional

import sys

import numpy as np
import torch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from models.lstm_model import create_lstm_model


def _ensure_onnx_available() -> None:
    try:
        import onnx  # type: ignore  # noqa: F401
    except ImportError as exc:
        raise SystemExit(f"导出失败：无法导入 onnx ({exc}).\n请执行 'pip install onnx' 后重试。") from exc


def _infer_num_classes(action_mapping_path: Path) -> Optional[int]:
    try:
        with action_mapping_path.open('r', encoding='utf-8') as f:
            payload = json.load(f)
        mapping = payload.get('action_mapping') or []
        return len(mapping) or None
    except FileNotFoundError:
        return None

def _infer_num_classes_from_state_dict(state_dict) -> Optional[int]:
    for key in ('fc.weight', 'fc.bias'):
        tensor = state_dict.get(key)
        if tensor is not None:
            return int(tensor.shape[0])
    return None


def export_to_onnx(
    weights_path: Path,
    output_path: Path,
    *,
    input_size: int = 3,
    hidden_size: int = 64,
    num_layers: int = 2,
    num_classes: Optional[int],
    seq_length: int = 33,
    opset: int = 16,
    verify: bool = True,
    action_mapping_path: Optional[Path] = None,
) -> None:
    device = torch.device('cpu')
    state_dict = torch.load(weights_path, map_location=device)

    inferred_classes = _infer_num_classes_from_state_dict(state_dict)
    mapping_classes = None
    if action_mapping_path is not None and action_mapping_path.exists():
        mapping_classes = _infer_num_classes(action_mapping_path)

    if num_classes is None:
        num_classes = inferred_classes or mapping_classes

    if num_classes is None:
        raise ValueError('无法确定类别数量，请提供 num_classes 或检查权重与映射配置。')

    if inferred_classes is not None and inferred_classes != num_classes:
        print(f"[export_to_onnx] 覆盖类别数: 使用权重中的 {inferred_classes} 替换传入的 {num_classes}。")
        num_classes = inferred_classes

    if mapping_classes is not None and mapping_classes != num_classes:
        raise ValueError(
            f"模型类别数({num_classes}) 与 action_mapping.json 中的动作数量({mapping_classes}) 不一致，请先修正映射再导出。"
        )

    model = create_lstm_model(
        input_size=input_size,
        hidden_size=hidden_size,
        num_layers=num_layers,
        num_classes=num_classes,
        device=device,
    )

    model.load_state_dict(state_dict, strict=False)
    model.eval()

    dummy_input = torch.zeros(1, seq_length, input_size, dtype=torch.float32, device=device)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    _ensure_onnx_available()
    torch.onnx.export(
        model,
        dummy_input,
        output_path,
        input_names=['pose_sequence'],
        output_names=['logits'],
        dynamic_axes={
            'pose_sequence': {0: 'batch', 1: 'sequence'},
            'logits': {0: 'batch'},
        },
        opset_version=opset,
    )

    print(f"ONNX model exported to: {output_path}")

    if not verify:
        return

    try:
        import onnxruntime as ort  # type: ignore
    except ImportError:
        print('onnxruntime not installed – skipping verification.')
        return

    ort_session = ort.InferenceSession(str(output_path), providers=['CPUExecutionProvider'])
    with torch.no_grad():
        pytorch_logits = model(dummy_input).cpu().numpy()
    ort_logits = ort_session.run(None, {'pose_sequence': dummy_input.cpu().numpy()})[0]
    max_diff = float(np.max(np.abs(pytorch_logits - ort_logits)))
    print(f"Verification finished. Max absolute difference: {max_diff:.6f}")



def main() -> None:
    default_weights = PROJECT_ROOT / 'weights' / 'lstm_model_weights.pth'
    default_output = PROJECT_ROOT / 'artifacts' / 'lstm_model.onnx'
    action_mapping_path = PROJECT_ROOT / 'action_mapping.json'

    parser = argparse.ArgumentParser(description='Export the trained LSTM classifier to ONNX.')
    parser.add_argument('--weights', type=Path, default=default_weights)
    parser.add_argument('--output', type=Path, default=default_output)
    parser.add_argument('--input-size', type=int, default=3)
    parser.add_argument('--hidden-size', type=int, default=64)
    parser.add_argument('--num-layers', type=int, default=2)
    parser.add_argument('--num-classes', type=int, default=None)
    parser.add_argument('--seq-length', type=int, default=33)
    parser.add_argument('--opset', type=int, default=16)
    parser.add_argument('--no-verify', action='store_true')

    args = parser.parse_args()

    num_classes = args.num_classes
    if num_classes is None:
        num_classes = _infer_num_classes(action_mapping_path)
    if num_classes is None:
        raise SystemExit('Failed to infer number of classes. Specify --num-classes explicitly.')

    export_to_onnx(
        weights_path=args.weights,
        output_path=args.output,
        input_size=args.input_size,
        hidden_size=args.hidden_size,
        num_layers=args.num_layers,
        num_classes=num_classes,
        seq_length=args.seq_length,
        opset=args.opset,
        verify=not args.no_verify,
        action_mapping_path=action_mapping_path,
    )


if __name__ == '__main__':
    main()
