"""Add ocr_words JSON column to pages table.

Revision ID: 0002_add_page_ocr_words
Revises: 0001_initial
Create Date: 2026-12-09
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from app.db import JSONVariant

revision = "0002_add_page_ocr_words"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("pages", sa.Column("ocr_words", JSONVariant(), nullable=True))


def downgrade() -> None:
    op.drop_column("pages", "ocr_words")
