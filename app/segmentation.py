"""Rule-first document segmentation with LLM tie-breaker for ambiguity."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.llm import LlmClient
from app.models import Page

INV_NO_RE = re.compile(r"(?:invoice\s*(?:no|number|#)|inv[\-#]\s*\d+|receipt\s*#)", re.I)
HEADING_RE = re.compile(r"^\s*(?:tax\s+)?(?:invoice|receipt|bill\s+of\s+sale)\b", re.I | re.M)
TOTAL_RE = re.compile(r"\b(?:grand\s+)?total\b", re.I)
SUPPLIER_RE = re.compile(r"(?:supplier|vendor|from)\s*[:\-]\s*(.+)", re.I)


@dataclass
class PageSegment:
    start_page: int
    end_page: int
    doc_kind: str  # invoice | receipt | other
    pages: list[Page]


def _classify_segment_rules(text: str) -> str | None:
    low = text.lower()
    has_receipt = "receipt" in low and ("total" in low or "paid" in low)
    has_invoice = bool(HEADING_RE.search(text) or INV_NO_RE.search(text))
    if has_receipt and "invoice" not in low:
        return "receipt"
    if has_invoice and TOTAL_RE.search(text):
        return "invoice"
    if len(text.strip()) < 30:
        return "other"
    return None


def segment_pages(pages: list[Page], llm: LlmClient) -> list[PageSegment]:
    if not pages:
        return []

    sorted_pages = sorted(pages, key=lambda p: p.page_no)
    groups: list[list[Page]] = [[sorted_pages[0]]]
    prev_saw_total = bool(TOTAL_RE.search(sorted_pages[0].text))
    prev_supplier_m = SUPPLIER_RE.search(sorted_pages[0].text)
    prev_supplier = prev_supplier_m.group(1).strip().lower() if prev_supplier_m else None

    for page in sorted_pages[1:]:
        cur_group = groups[-1]
        has_inv_start = bool(HEADING_RE.search(page.text) or INV_NO_RE.search(page.text))
        cur_sup_m = SUPPLIER_RE.search(page.text)
        cur_supplier = cur_sup_m.group(1).strip().lower() if cur_sup_m else None
        supplier_changed = bool(
            prev_supplier and cur_supplier and cur_supplier != prev_supplier
        )

        # Start new segment if max 4 pages reached, or new invoice/heading after total, or supplier changed
        if len(cur_group) >= 4 or (has_inv_start and prev_saw_total) or supplier_changed:
            groups.append([page])
            prev_saw_total = bool(TOTAL_RE.search(page.text))
            prev_supplier = cur_supplier
        else:
            cur_group.append(page)
            prev_saw_total = prev_saw_total or bool(TOTAL_RE.search(page.text))
            if cur_supplier:
                prev_supplier = cur_supplier

    segments: list[PageSegment] = []
    for grp in groups:
        combined = "\n".join(p.text for p in grp)
        kind = _classify_segment_rules(combined)
        if kind is None:
            first_lines = "\n".join(
                "\n".join(p.text.splitlines()[:5]) for p in grp
            )
            kind = llm.classify_segment_kind(first_lines)
        segments.append(
            PageSegment(
                start_page=grp[0].page_no,
                end_page=grp[-1].page_no,
                doc_kind=kind,
                pages=grp,
            )
        )
    return segments
