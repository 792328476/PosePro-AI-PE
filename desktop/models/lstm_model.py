"""Reusable LSTM network definition for pose sequence classification."""
from __future__ import annotations

from typing import Optional

import torch
import torch.nn as nn

__all__ = ["LSTMModel", "create_lstm_model"]


class LSTMModel(nn.Module):
    """Simple multi-layer LSTM classifier used for pose sequence recognition."""

    def __init__(
        self,
        input_size: int,
        hidden_size: int,
        num_layers: int,
        num_classes: int,
        *,
        batch_first: bool = True,
    ) -> None:
        super().__init__()
        self.input_size = input_size
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        self.num_classes = num_classes
        self.batch_first = batch_first

        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=batch_first,
        )
        self.fc = nn.Linear(hidden_size, num_classes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:  # type: ignore[override]
        if x.dim() != 3:
            raise ValueError(
                f"Expected input with shape (batch, seq_len, {self.input_size}), got {tuple(x.shape)}"
            )

        batch_size = x.size(0)
        h0 = torch.zeros(self.num_layers, batch_size, self.hidden_size, device=x.device)
        c0 = torch.zeros(self.num_layers, batch_size, self.hidden_size, device=x.device)

        out, _ = self.lstm(x, (h0, c0))
        logits = self.fc(out[:, -1, :])
        return logits


def create_lstm_model(
    *,
    input_size: int = 3,
    hidden_size: int = 64,
    num_layers: int = 2,
    num_classes: int = 5,
    device: Optional[torch.device] = None,
) -> LSTMModel:
    model = LSTMModel(
        input_size=input_size,
        hidden_size=hidden_size,
        num_layers=num_layers,
        num_classes=num_classes,
    )
    if device is not None:
        model = model.to(device)
    return model
