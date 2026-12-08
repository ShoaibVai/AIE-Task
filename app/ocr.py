"""OCR engine abstraction and OpenCV image preprocessing."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageFilter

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


_cached_engine: OcrEngine | None = None


def get_ocr_engine(preferred: str = "paddle") -> OcrEngine:
    global _cached_engine
    if _cached_engine is not None:
        return _cached_engine
    if preferred == "paddle":
        try:
            _cached_engine = PaddleOcrEngine()
            return _cached_engine
        except Exception:
            pass
    _cached_engine = TesseractOcrEngine()
    return _cached_engine
