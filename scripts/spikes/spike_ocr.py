"""Spike (a): OCR on a synthetic PNG (PaddleOCR CPU, fallback Tesseract)."""

from __future__ import annotations

import os
import tempfile
import time

from PIL import Image, ImageDraw


def create_test_png(path: str) -> None:
    img = Image.new("RGB", (800, 200), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 30), "INVOICE #INV-1001", fill=(0, 0, 0))
    draw.text((20, 70), "Supplier: Acme Corp", fill=(0, 0, 0))
    draw.text((20, 110), "Total: 125.00 USD", fill=(0, 0, 0))
    img.save(path, format="PNG")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        png_path = os.path.join(tmpdir, "invoice.png")
        create_test_png(png_path)

        engine_used = None
        version = "unknown"
        text_out = ""
        t0 = time.perf_counter()

        try:
            import paddleocr  # type: ignore

            version = getattr(paddleocr, "__version__", "installed")
            ocr = paddleocr.PaddleOCR(use_angle_cls=True, lang="en", use_gpu=False, show_log=False)
            result = ocr.ocr(png_path, cls=True)
            lines = []
            for block in result or []:
                for item in block or []:
                    if len(item) >= 2 and isinstance(item[1], (list, tuple)):
                        lines.append(str(item[1][0]))
            text_out = "\n".join(lines)
            engine_used = "PaddleOCR"
        except Exception as exc:
            print(f"PaddleOCR unavailable ({exc}); falling back to Tesseract")
            import pytesseract  # type: ignore

            version = str(pytesseract.get_tesseract_version())
            text_out = pytesseract.image_to_string(Image.open(png_path))
            engine_used = "Tesseract"

        elapsed = time.perf_counter() - t0
        print(f"Engine: {engine_used} | Version: {version} | sec/page: {elapsed:.3f}")
        print(f"Extracted text: {text_out.strip()!r}")
        assert "INV" in text_out.upper() or "1001" in text_out or "ACME" in text_out.upper(), (
            f"OCR failed to read expected text: {text_out!r}"
        )
        print("OK")


if __name__ == "__main__":
    main()
