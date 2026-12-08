"""Spike (d): libmagic detection for pdf, png, xlsx, csv."""

from __future__ import annotations

import io
import os
import tempfile

import magic
import openpyxl
from PIL import Image


def make_samples(tmpdir: str) -> dict[str, str]:
    samples: dict[str, str] = {}

    # 1. Minimal PDF
    pdf_path = os.path.join(tmpdir, "sample.pdf")
    with open(pdf_path, "wb") as f:
        f.write(
            b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
            b"2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj\n"
            b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R>>endobj\n"
            b"xref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n"
            b"0000000052 00000 n \n0000000101 00000 n \n"
            b"trailer<</Size 4/Root 1 0 R>>\nstartxref\n169\n%%EOF\n"
        )
    samples["pdf"] = pdf_path

    # 2. PNG
    png_path = os.path.join(tmpdir, "sample.png")
    img = Image.new("RGB", (64, 64), color=(255, 255, 255))
    img.save(png_path, format="PNG")
    samples["png"] = png_path

    # 3. XLSX
    xlsx_path = os.path.join(tmpdir, "sample.xlsx")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["invoice_number", "total"])
    ws.append(["INV-001", "100.00"])
    wb.save(xlsx_path)
    samples["xlsx"] = xlsx_path

    # 4. CSV
    csv_path = os.path.join(tmpdir, "sample.csv")
    with open(csv_path, "w", encoding="utf-8") as f:
        f.write("invoice_number,supplier,total\nINV-001,Acme Corp,100.00\n")
    samples["csv"] = csv_path

    return samples


def main() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        samples = make_samples(tmpdir)
        for kind, path in samples.items():
            mime = magic.from_file(path, mime=True)
            print(f"{kind}: {mime}")
            if kind == "pdf":
                assert mime == "application/pdf", f"Unexpected mime for pdf: {mime}"
            elif kind == "png":
                assert mime == "image/png", f"Unexpected mime for png: {mime}"
            elif kind == "xlsx":
                assert mime in (
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "application/zip",
                ), f"Unexpected mime for xlsx: {mime}"
            elif kind == "csv":
                assert mime in ("text/csv", "text/plain", "application/csv"), (
                    f"Unexpected mime for csv: {mime}"
                )
    print("OK")


if __name__ == "__main__":
    main()
