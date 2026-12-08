"""OCR engine abstraction and OpenCV image preprocessing."""

from __future__ import annotations

import logging
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageFilter

logger = logging.getLogger(__name__)

try:
    import cv2  # type: ignore

    HAS_CV2 = True
except Exception:
    cv2 = None
    HAS_CV2 = False


@dataclass
class OcrResult:
    text: str
    confidence: float


class OcrEngine(ABC):
    @abstractmethod
    def recognize(self, image: np.ndarray, timeout_sec: int = 60) -> OcrResult:
        """Run OCR on a preprocessed grayscale/BGR numpy image."""


def preprocess_image_for_ocr(image: np.ndarray) -> np.ndarray:
    """Gray -> denoise -> deskew -> adaptive threshold."""
    if HAS_CV2 and cv2 is not None:
        if image.ndim == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        denoised = cv2.fastNlMeansDenoising(gray, h=10, templateWindowSize=7, searchWindowSize=21)

        coords = np.column_stack(np.where(denoised < 200))
        if len(coords) > 20:
            angle = cv2.minAreaRect(coords)[-1]
            if angle < -45:
                angle = -(90 + angle)
            else:
                angle = -angle
            if 0.5 < abs(angle) < 15.0:
                h, w = denoised.shape[:2]
                center = (w // 2, h // 2)
                mat = cv2.getRotationMatrix2D(center, angle, 1.0)
                denoised = cv2.warpAffine(
                    denoised, mat, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
                )

        thresh: np.ndarray = cv2.adaptiveThreshold(
            denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
        )
        return thresh

    # Pillow + NumPy fallback when OpenCV shared library cannot load on host
    pil_img = Image.fromarray(image).convert("L").filter(ImageFilter.MedianFilter(size=3))
    arr = np.asarray(pil_img, dtype=np.uint8)
    mean_val = float(arr.mean())
    thresh_val = max(80, min(200, int(mean_val * 0.85)))
    return np.where(arr > thresh_val, np.uint8(255), np.uint8(0))


class PaddleOcrEngine(OcrEngine):
    def __init__(self) -> None:
        import paddleocr  # type: ignore

        self._ocr = paddleocr.PaddleOCR(
            use_angle_cls=True, lang="en", use_gpu=False, show_log=False
        )

    def recognize(self, image: np.ndarray, timeout_sec: int = 60) -> OcrResult:
        result = self._ocr.ocr(image, cls=True)
        lines: list[str] = []
        scores: list[float] = []
        for block in result or []:
            for item in block or []:
                if len(item) >= 2 and isinstance(item[1], (list, tuple)):
                    lines.append(str(item[1][0]))
                    scores.append(float(item[1][1]))
        mean_conf = sum(scores) / len(scores) if scores else 0.0
        return OcrResult(text="\n".join(lines), confidence=round(mean_conf, 4))


class TesseractOcrEngine(OcrEngine):
    def recognize(self, image: np.ndarray, timeout_sec: int = 60) -> OcrResult:
        import pytesseract  # type: ignore

        pil_img = Image.fromarray(image)
        data = pytesseract.image_to_data(
            pil_img, output_type=pytesseract.Output.DICT, timeout=timeout_sec
        )
        words: list[str] = []
        confs: list[float] = []
        for txt, conf in zip(data.get("text", []), data.get("conf", []), strict=False):
            t = str(txt).strip()
            try:
                c = float(conf)
            except (TypeError, ValueError):
                c = -1.0
            if t and c >= 0:
                words.append(t)
                confs.append(c / 100.0)
        text = pytesseract.image_to_string(pil_img, timeout=timeout_sec).strip()
        mean_conf = sum(confs) / len(confs) if confs else (0.5 if text else 0.0)
        if math.isnan(mean_conf):
            mean_conf = 0.0
        return OcrResult(text=text, confidence=round(max(0.0, min(1.0, mean_conf)), 4))


class OxrOcrEngine(OcrEngine):
    """SoMarkAI/OXR-1.0 vision-language OCR engine via Hugging Face transformers."""

    DEFAULT_PROMPT = "Recognize the whole page content of the image."

    def __init__(
        self,
        model_path: str = "./models/OXR-1.0",
        max_new_tokens: int = 2048,
    ) -> None:
        import torch
        from transformers import AutoConfig, AutoModel, AutoModelForCausalLM
        from transformers.dynamic_module_utils import get_class_from_dynamic_module

        self._torch = torch
        self._max_new_tokens = max_new_tokens
        local_dir = Path(model_path)
        local_only = local_dir.exists()
        resolved = str(local_dir) if local_only else "SoMarkAI/OXR-1.0"

        # Register dynamic Siglip2NavitConfig against Siglip2NavitModel when
        # transformers loads configuration_oxr and modeling_oxr under separate module hashes.
        try:
            cfg = AutoConfig.from_pretrained(
                resolved, trust_remote_code=True, local_files_only=local_only
            )
            if hasattr(cfg, "vit_config"):
                vit_cls = get_class_from_dynamic_module(
                    "modeling_oxr.Siglip2NavitModel", resolved, local_files_only=local_only
                )
                AutoModel.register(type(cfg.vit_config), vit_cls, exist_ok=True)
        except Exception:
            cfg = None

        self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self._dtype = torch.bfloat16 if self._device.type == "cuda" else torch.float32
        pretrained_kwargs: dict[str, Any] = {
            "trust_remote_code": True,
            "dtype": self._dtype,
            "local_files_only": local_only,
        }
        if cfg is not None:
            pretrained_kwargs["config"] = cfg
        model: Any = AutoModelForCausalLM.from_pretrained(resolved, **pretrained_kwargs)
        model.to(self._device)
        # Re-initialize non-persistent indicator_token_indices buffer in case
        # transformers meta-device loading left it uninitialized.
        if hasattr(model, "indicator_token_indices") and hasattr(model, "config"):
            v_size = int(model.config.visual_vocab_size)
            model.indicator_token_indices = torch.arange(
                v_size - 4, v_size, dtype=torch.long, device=self._device
            )
        model.eval()
        self._model = model

    def recognize(self, image: np.ndarray, timeout_sec: int = 60) -> OcrResult:
        pil_img = Image.fromarray(image).convert("RGB")
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": pil_img},
                    {"type": "text", "text": self.DEFAULT_PROMPT},
                ],
            }
        ]
        input_ids, pixel_values, grid_thws = self._model.preprocess_inputs(messages)
        input_ids = input_ids.to(self._device)
        if pixel_values is not None:
            pixel_values = pixel_values.to(device=self._device, dtype=self._dtype)
        if grid_thws is not None:
            grid_thws = grid_thws.to(self._device)

        with self._torch.inference_mode():
            output_ids = self._model.generate(
                inputs=input_ids,
                pixel_values=pixel_values,
                grid_thws=grid_thws,
                max_new_tokens=self._max_new_tokens,
                max_time=float(timeout_sec),
                do_sample=False,
            )

        text = self._model.text_tokenizer.decode(output_ids[0], skip_special_tokens=True).strip()
        confidence = 0.95 if text else 0.0
        return OcrResult(text=text, confidence=confidence)


_cached_engine: OcrEngine | None = None


def get_ocr_engine(preferred: str = "oxr") -> OcrEngine:
    global _cached_engine
    if _cached_engine is not None:
        return _cached_engine
    if preferred == "oxr":
        try:
            from app.config import get_settings

            cfg = get_settings()
            _cached_engine = OxrOcrEngine(
                model_path=cfg.oxr_model_path,
                max_new_tokens=cfg.oxr_max_new_tokens,
            )
            return _cached_engine
        except Exception as exc:
            logger.warning("Failed to initialize OxrOcrEngine, falling back: %s", exc)
    if preferred in ("paddle", "oxr"):
        try:
            _cached_engine = PaddleOcrEngine()
            return _cached_engine
        except Exception:
            pass
    _cached_engine = TesseractOcrEngine()
    return _cached_engine
