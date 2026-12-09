"""Unit tests for OxrOcrEngine and get_ocr_engine fallback logic."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

import app.ocr as ocr_mod
from app.config import get_settings
from app.ocr import OcrSpaceOcrEngine, OxrOcrEngine, TesseractOcrEngine, get_ocr_engine


def test_oxr_ocr_engine_recognize(monkeypatch: pytest.MonkeyPatch, tmp_path: object) -> None:
    torch = pytest.importorskip("torch")
    transformers = pytest.importorskip("transformers")

    class _FakeTokenizer:
        def decode(self, token_ids: Any, skip_special_tokens: bool = True) -> str:
            return "Invoice #1042\nTotal: $125.00"

    class _FakeOxrModel:
        def __init__(self) -> None:
            self.text_tokenizer = _FakeTokenizer()
            self.eval_called = False
            self.last_messages: list[dict[str, Any]] = []

        def to(self, _device: Any) -> _FakeOxrModel:
            return self

        def eval(self) -> _FakeOxrModel:
            self.eval_called = True
            return self

        def preprocess_inputs(self, messages: list[dict[str, Any]]) -> tuple[Any, Any, Any]:
            self.last_messages = messages
            return (
                torch.tensor([[1, 2, 3]], dtype=torch.long),
                torch.zeros((1, 3, 16, 16), dtype=torch.float32),
                torch.tensor([[1, 2, 2]], dtype=torch.long),
            )

        def generate(self, **kwargs: object) -> Any:
            return torch.tensor([[10, 11, 12]], dtype=torch.long)

    fake_model = _FakeOxrModel()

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


def test_ocrspace_ocr_engine_recognize_and_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    captured: dict[str, Any] = {}

    class _FakeResp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {
                "IsErroredOnProcessing": False,
                "ParsedResults": [{"ParsedText": "INVOICE\t\r\nInvoice Number: INV-2026-0016\t\r\nTotal: 1678.52 GBP\t\r\n"}],
            }

    def _fake_post(url: str, **kwargs: Any) -> _FakeResp:
        captured["url"] = url
        captured["headers"] = kwargs.get("headers")
        captured["data"] = kwargs.get("data")
        return _FakeResp()

    monkeypatch.setattr(httpx, "post", _fake_post)
    engine = OcrSpaceOcrEngine(api_key="test-ocr-key")
    img = np.full((64, 128), 255, dtype=np.uint8)
    res = engine.recognize(img, timeout_sec=30)
    assert captured["url"] == OcrSpaceOcrEngine.DEFAULT_ENDPOINT
    assert captured["headers"] == {"apikey": "test-ocr-key"}
    assert captured["data"]["OCREngine"] == "2"
    assert res.text == "INVOICE\nInvoice Number: INV-2026-0016\nTotal: 1678.52 GBP"
    assert res.confidence == 0.95

    # get_ocr_engine("ocrspace") selects OcrSpaceOcrEngine when key is set, else falls back
    monkeypatch.setattr(ocr_mod, "_cached_engine", None)
    monkeypatch.setattr(ocr_mod, "_cached_preferred", None)
    monkeypatch.setenv("OCR_SPACE_API_KEY", "test-ocr-key")
    get_settings.cache_clear()
    assert isinstance(get_ocr_engine("ocrspace"), OcrSpaceOcrEngine)

    monkeypatch.setattr(ocr_mod, "_cached_engine", None)
    monkeypatch.setattr(ocr_mod, "_cached_preferred", None)
    monkeypatch.setenv("OCR_SPACE_API_KEY", "")
    monkeypatch.setattr(ocr_mod, "OxrOcrEngine", lambda **_kw: (_ for _ in ()).throw(RuntimeError("no oxr")))
    monkeypatch.setattr(ocr_mod, "PaddleOcrEngine", lambda: (_ for _ in ()).throw(RuntimeError("no paddle")))
    get_settings.cache_clear()
    assert isinstance(get_ocr_engine("ocrspace"), TesseractOcrEngine)
    monkeypatch.setattr(ocr_mod, "_cached_engine", None)
    monkeypatch.setattr(ocr_mod, "_cached_preferred", None)
    get_settings.cache_clear()
