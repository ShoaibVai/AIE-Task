# 5-Minute Demo Script

1. **Start Stack**: Run `make up` (or local `uvicorn app.main:app` + `npm run dev` in `frontend/`). Open `http://localhost:5173`.
2. **Happy Path (0:00–1:00)**: Drag-and-drop `data/dataset/test/digital_01.pdf`. Watch the batch poller transition `queued -> processing -> completed`, then click **Inspect** to show extracted fields, confidence badges, source snippets, and original file view.
3. **Failure Case (1:00–1:45)**: Upload `data/dataset/test/locked.pdf` (password-protected) and `empty.pdf` together in one batch. Show HTTP 202 per-file rejection (`EMPTY_FILE`) for `empty.pdf` without failing the batch, and `failed` status with clear reason for `locked.pdf`.
4. **Flagged Math Mismatch (1:45–2:30)**: Inspect `digital_00.pdf` (injected V5 math error). Point out `[NEEDS REVIEW]` and the `[V5] Subtotal + tax != total` error.
5. **Manual Correction + Reprocess (2:30–3:30)**: Edit `total` inline to match `subtotal + tax`, click **Save Corrections** (`PATCH /invoices/{id}`), and show `needs_review` clears. Click **Reprocess (keep edits)** and confirm the manual override survives.
6. **Semantic Search (3:30–4:15)**: Switch to **Search**, toggle **Semantic**, query `"cloud compute hosting"`, and open the top-scored result.
7. **Cross-Check Mismatch (4:15–5:00)**: Upload `data/dataset/test/ledger.xlsx`, switch to **Cross-Checks**, click **Run Cross-Verification**, and inspect the `mismatched` total diff and `unmatched` extra row.
