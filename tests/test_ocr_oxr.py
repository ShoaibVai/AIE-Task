"""Unit tests for OxrOcrEngine and get_ocr_engine fallback logic."""

from __future__ import annotations

import numpy as np
import torch

import app.ocr as ocr_mod
from app.ocr import OxrOcrEngine, TesseractOcrEngine, get_ocr_engine


class _FakeTokenizer:
    def decode(self, token_ids: torch.Tensor, skip_special_tokens: bool = True) -> str:
        return "Invoice #1042\nTotal: $125.00"


class _FakeOxrModel:
    def __init__(self) -> None:
        self.text_tokenizer = _FakeTokenizer()
        self.eval_called = False
        self.last_messages: list[dict] = []

    def to(self, _device: torch.device) -> _FakeOxrModel:
        return self

    def eval(self) -> _FakeOxrModel:
        self.eval_called = True
        return self

    def preprocess_inputs(
        self, messages: list[dict]
    ) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        self.last_messages = messages
        return (
            torch.tensor([[1, 2, 3]], dtype=torch.long),
            torch.zeros((1, 3, 16, 16), dtype=torch.float32),
            torch.tensor([[1, 2, 2]], dtype=torch.long),
        )

    def generate(self, **kwargs: object) -> torch.Tensor:
        return torch.tensor([[10, 11, 12]], dtype=torch.long)


def test_oxr_ocr_engine_recognize(monkeypatch, tmp_path) -> None:
    fake_model = _FakeOxrModel()
    import transformers

    monkeypatch.setattr(
        transformers.AutoModelForCausalLM,
        "from_pretrained",
        lambda *args, **kwargs: fake_model,
    )

    engine = OxrOcrEngine(model_path=str(tmp_path), max_new_tokens=512)
    assert fake_model.eval_called is True

    img = np.full((64, 128), 255, dtype=np.uint8)
    res = engine.recognize(img, timeout_sec=30)
    assert res.text == "Invoice #1042\nTotal: $125.00"
    assert res.confidence == 0.95
    assert fake_model.last_messages[0]["content"][1]["text"] == OxrOcrEngine.DEFAULT_PROMPT


def test_get_ocr_engine_oxr_fallback(monkeypatch) -> None:
    monkeypatch.setattr(ocr_mod, "_cached_engine", None)
    monkeypatch.setattr(
        ocr_mod,
        "OxrOcrEngine",
        lambda **_kw: (_ for _ in ()).throw(RuntimeError("model missing")),
    )
    monkeypatch.setattr(
        ocr_mod,
        "PaddleOcrEngine",
        lambda: (_ for _ in ()).throw(RuntimeError("paddle missing")),
    )
    engine = get_ocr_engine("oxr")
    assert isinstance(engine, TesseractOcrEngine)
    monkeypatch.setattr(ocr_mod, "_cached_engine", None)
