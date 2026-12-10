"""OCR engine abstraction and OpenCV image preprocessing."""

from __future__ import annotations

import io
import logging
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import numpy as np
from PIL import Image, ImageFilter

logger = logging.getLogger(__name__)

cv2: Any = None
try:
    import cv2 as _cv2

    cv2 = _cv2
    HAS_CV2 = True
except Exception:
    HAS_CV2 = False


@dataclass
class OcrResult:
    text: str
    confidence: float
    words: list[tuple[str, float]] = field(default_factory=list)


class OcrEngine(ABC):
    @abstractmethod
    def recognize(self, image: np.ndarray, timeout_sec: int = 60) -> OcrResult:
        """Run OCR on a preprocessed grayscale/BGR numpy image."""


def _estimate_skew_angle(gray: np.ndarray) -> float:
    """Estimate text-line skew angle in degrees using horizontal line contours."""
    if not HAS_CV2 or cv2 is None:
        return 0.0
    mask = (gray < 210).astype(np.uint8) * 255
    h, w = gray.shape[:2]
    kw = max(25, w // 40)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kw, 3))
    connected = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    contours_res = cv2.findContours(connected, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = contours_res[0] if len(contours_res) == 2 else contours_res[1]

    angles: list[float] = []
    for cnt in contours:
        _, _, cw, ch = cv2.boundingRect(cnt)
        if cw < max(40, w // 15) or cw < 2.5 * max(ch, 1) or len(cnt) < 5:
            continue
        vx_arr, vy_arr, _, _ = cv2.fitLine(cnt, cv2.DIST_L2, 0, 0.01, 0.01)
        vx = float(np.asarray(vx_arr).reshape(-1)[0])
        vy = float(np.asarray(vy_arr).reshape(-1)[0])
        ang = math.degrees(math.atan2(vy, vx))
        if -15.0 < ang < 15.0:
            angles.append(ang)

    if not angles:
        return 0.0
    return float(np.median(angles))


def preprocess_image_for_ocr(
    image: np.ndarray,
    upscale: bool = False,
    mode: Literal["tesseract", "neural"] = "tesseract",
    variant: str = "default",
) -> np.ndarray:
    """Preprocess image for OCR (engine-aware: neural engines avoid hard binarization)."""
    if HAS_CV2 and cv2 is not None:
        if image.ndim == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        if mode == "neural":
            work = image.copy()
            if upscale:
                h0, w0 = work.shape[:2]
                min_side = min(h0, w0)
                if min_side < 1600:
                    scale = min(2.5, 1600.0 / max(min_side, 1))
                    work = cv2.resize(
                        work,
                        (int(round(w0 * scale)), int(round(h0 * scale))),
                        interpolation=cv2.INTER_CUBIC,
                    )
                    gray = cv2.cvtColor(work, cv2.COLOR_BGR2GRAY) if work.ndim == 3 else work
            angle = _estimate_skew_angle(gray)
            if 0.8 < abs(angle) < 15.0:
                h, w = work.shape[:2]
                mat = cv2.getRotationMatrix2D((w // 2, h // 2), angle, 1.0)
                border_val: Any = (255, 255, 255) if work.ndim == 3 else 255
                work = cv2.warpAffine(
                    work,
                    mat,
                    (w, h),
                    flags=cv2.INTER_CUBIC,
                    borderMode=cv2.BORDER_CONSTANT,
                    borderValue=border_val,
                )
            if variant == "clahe":
                g = cv2.cvtColor(work, cv2.COLOR_BGR2GRAY) if work.ndim == 3 else work
                clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
                return np.asarray(clahe.apply(g), dtype=np.uint8)
            return work

        # Tesseract mode: denoise and deskew
        bg = gray[gray > 215]
        bg_std = float(bg.std()) if len(bg) > 100 else 0.0
        if bg_std > 2.2 or not upscale:
            h_param = 8 if upscale else 10
            denoised = cv2.fastNlMeansDenoising(
                gray, h=h_param, templateWindowSize=7, searchWindowSize=21
            )
        else:
            denoised = gray

        applied_scale = 1.0
        if upscale:
            h0, w0 = denoised.shape[:2]
            min_side = min(h0, w0)
            if min_side < 2480:
                applied_scale = min(3.5, 2480.0 / max(min_side, 1))
                denoised = cv2.resize(
                    denoised,
                    (int(round(w0 * applied_scale)), int(round(h0 * applied_scale))),
                    interpolation=cv2.INTER_CUBIC,
                )

        angle = _estimate_skew_angle(denoised)
        if 0.8 < abs(angle) < 15.0:
            h, w = denoised.shape[:2]
            center = (w // 2, h // 2)
            mat = cv2.getRotationMatrix2D(center, angle, 1.0)
            denoised = cv2.warpAffine(
                denoised,
                mat,
                (w, h),
                flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=255,
            )

        if variant in ("clahe", "soft_grayscale"):
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(denoised)
            blurred = cv2.GaussianBlur(enhanced, (0, 0), sigmaX=1.5)
            return np.asarray(cv2.addWeighted(enhanced, 1.5, blurred, -0.5, 0), dtype=np.uint8)

        if upscale:
            sig = max(1.5, 0.9 * applied_scale)
            blurred = cv2.GaussianBlur(denoised, (0, 0), sigmaX=sig)
            sharpened = cv2.addWeighted(denoised, 2.5, blurred, -1.5, 0)
            if int(sharpened.max()) > int(sharpened.min()):
                sharpened = cv2.normalize(sharpened, None, 0, 255, cv2.NORM_MINMAX)
            mask = cv2.adaptiveThreshold(
                sharpened, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 101, 14
            )
            fg_mask = cv2.erode(mask, np.ones((3, 3), np.uint8), iterations=1)
            return np.where(fg_mask == 0, sharpened, np.uint8(255))

        thresh: np.ndarray = cv2.adaptiveThreshold(
            denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
        )
        return thresh

    # Pillow + NumPy fallback when OpenCV shared library cannot load on host
    pil_img = Image.fromarray(image).convert("L").filter(ImageFilter.MedianFilter(size=3))
    arr = np.asarray(pil_img, dtype=np.uint8)
    if mode == "neural":
        return arr
    mean_val = float(arr.mean())
    thresh_val = max(80, min(200, int(mean_val * 0.85)))
    return np.where(arr > thresh_val, np.uint8(255), np.uint8(0))


class PaddleOcrEngine(OcrEngine):
    def __init__(self) -> None:
        import paddleocr

        self._ocr = paddleocr.PaddleOCR(
            use_angle_cls=True, lang="en", use_gpu=False, show_log=False
        )

    def recognize(self, image: np.ndarray, timeout_sec: int = 60) -> OcrResult:
        result = self._ocr.ocr(image, cls=True)
        lines: list[str] = []
        scores: list[float] = []
        words: list[tuple[str, float]] = []
        for block in result or []:
            for item in block or []:
                if len(item) >= 2 and isinstance(item[1], (list, tuple)):
                    line_txt = str(item[1][0])
                    score = float(item[1][1])
                    lines.append(line_txt)
                    scores.append(score)
                    for tok in line_txt.split():
                        words.append((tok, round(score, 4)))
        mean_conf = sum(scores) / len(scores) if scores else 0.0
        return OcrResult(text="\n".join(lines), confidence=round(mean_conf, 4), words=words)


class RapidOcrEngine(OcrEngine):
    """Lightweight CPU ONNX OCR engine using PaddleOCR weights via rapidocr_onnxruntime."""

    def __init__(self) -> None:
        from rapidocr_onnxruntime import RapidOCR

        self._ocr = RapidOCR()

    def recognize(self, image: np.ndarray, timeout_sec: int = 60) -> OcrResult:
        result, _ = self._ocr(image)
        if not result:
            return OcrResult(text="", confidence=0.0, words=[])
        lines: list[str] = []
        scores: list[float] = []
        words: list[tuple[str, float]] = []
        for item in result:
            if len(item) >= 3:
                line_txt = str(item[1]).strip()
                score = float(item[2])
                if line_txt:
                    lines.append(line_txt)
                    scores.append(score)
                    for tok in line_txt.split():
                        words.append((tok, round(max(0.0, min(1.0, score)), 4)))
        mean_conf = sum(scores) / len(scores) if scores else 0.0
        return OcrResult(
            text="\n".join(lines),
            confidence=round(max(0.0, min(1.0, mean_conf)), 4),
            words=words,
        )


class TesseractOcrEngine(OcrEngine):
    def __init__(self) -> None:
        import shutil

        import pytesseract

        if shutil.which(pytesseract.pytesseract.tesseract_cmd) is None:
            for candidate in (
                r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            ):
                if Path(candidate).exists():
                    pytesseract.pytesseract.tesseract_cmd = candidate
                    break

    def recognize(self, image: np.ndarray, timeout_sec: int = 60) -> OcrResult:
        import pytesseract

        pil_img = Image.fromarray(image)
        tess_cfg = "--oem 3 --psm 6"
        data = pytesseract.image_to_data(
            pil_img, config=tess_cfg, output_type=pytesseract.Output.DICT, timeout=timeout_sec
        )
        words: list[tuple[str, float]] = []
        confs: list[float] = []
        line_groups: dict[tuple[int, int, int], list[str]] = {}
        texts = data.get("text", [])
        raw_confs = data.get("conf", [])
        blocks = data.get("block_num", [0] * len(texts))
        pars = data.get("par_num", [0] * len(texts))
        line_nums = data.get("line_num", [0] * len(texts))

        for txt, conf, b_num, p_num, l_num in zip(
            texts, raw_confs, blocks, pars, line_nums, strict=False
        ):
            t = str(txt).strip()
            try:
                c = float(conf)
            except (TypeError, ValueError):
                c = -1.0
            if t and c >= 0:
                norm_c = max(0.0, min(1.0, c / 100.0))
                words.append((t, round(norm_c, 4)))
                confs.append(norm_c)
                key = (int(b_num), int(p_num), int(l_num))
                line_groups.setdefault(key, []).append(t)

        text = "\n".join(" ".join(toks) for toks in line_groups.values()).strip()
        mean_conf = sum(confs) / len(confs) if confs else (0.5 if text else 0.0)
        if math.isnan(mean_conf):
            mean_conf = 0.0
        return OcrResult(
            text=text,
            confidence=round(max(0.0, min(1.0, mean_conf)), 4),
            words=words,
        )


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


class OcrSpaceOcrEngine(OcrEngine):
    """Cloud OCR engine using the OCR.space REST API."""

    DEFAULT_ENDPOINT = "https://api.ocr.space/parse/image"

    def __init__(
        self,
        api_key: str,
        endpoint: str = DEFAULT_ENDPOINT,
        ocr_engine_version: str = "2",
    ) -> None:
        if not api_key or not api_key.strip():
            raise ValueError("OCR_SPACE_API_KEY is required for OcrSpaceOcrEngine")
        self._api_key = api_key.strip()
        self._endpoint = endpoint
        self._ocr_engine_version = ocr_engine_version

    def recognize(self, image: np.ndarray, timeout_sec: int = 60) -> OcrResult:
        import httpx

        pil_img = Image.fromarray(image)
        buf = io.BytesIO()
        pil_img.save(buf, format="PNG")
        resp = httpx.post(
            self._endpoint,
            headers={"apikey": self._api_key},
            files={"file": ("page.png", buf.getvalue(), "image/png")},
            data={
                "language": "eng",
                "OCREngine": self._ocr_engine_version,
                "scale": "true",
                "isTable": "true",
            },
            timeout=float(timeout_sec),
        )
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("IsErroredOnProcessing"):
            raise RuntimeError(f"OCR.space error: {payload.get('ErrorMessage')}")
        parsed = payload.get("ParsedResults") or []
        raw_text = str(parsed[0].get("ParsedText") or "") if parsed else ""
        text = "\n".join(ln.rstrip(" \t") for ln in raw_text.splitlines()).strip()
        confidence = 0.95 if text else 0.0
        return OcrResult(text=text, confidence=confidence)


_cached_engine: OcrEngine | None = None
_cached_preferred: str | None = None


def get_ocr_engine(preferred: str = "ocrspace") -> OcrEngine:
    global _cached_engine, _cached_preferred
    if _cached_engine is not None and _cached_preferred == preferred:
        return _cached_engine

    from app.config import get_settings

    cfg = get_settings()

    def _try_ocrspace() -> OcrEngine | None:
        if not cfg.ocr_space_api_key:
            return None
        try:
            return OcrSpaceOcrEngine(api_key=cfg.ocr_space_api_key)
        except Exception as exc:
            logger.warning("Failed to initialize OcrSpaceOcrEngine: %s", exc)
            return None

    def _try_oxr() -> OcrEngine | None:
        try:
            return OxrOcrEngine(
                model_path=cfg.oxr_model_path,
                max_new_tokens=cfg.oxr_max_new_tokens,
            )
        except Exception as exc:
            logger.warning("Failed to initialize OxrOcrEngine, falling back: %s", exc)
            return None

    def _try_paddle() -> OcrEngine | None:
        try:
            return PaddleOcrEngine()
        except Exception:
            return None

    def _try_rapidocr() -> OcrEngine | None:
        try:
            return RapidOcrEngine()
        except Exception:
            return None

    if preferred == "ocrspace":
        eng = _try_ocrspace() or _try_oxr() or _try_paddle() or TesseractOcrEngine()
    elif preferred == "oxr":
        eng = _try_oxr() or _try_paddle() or TesseractOcrEngine()
    elif preferred == "paddle":
        eng = _try_paddle() or _try_rapidocr() or TesseractOcrEngine()
    elif preferred == "rapidocr":
        eng = _try_rapidocr() or _try_paddle() or TesseractOcrEngine()
    else:
        eng = TesseractOcrEngine()

    _cached_engine = eng
    _cached_preferred = preferred
    return _cached_engine
