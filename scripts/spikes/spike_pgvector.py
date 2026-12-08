"""Spike (c): pgvector + HNSW insert/query via SQLAlchemy."""

from __future__ import annotations

import os
import sys


def main() -> None:
    db_url = os.getenv("DATABASE_URL")
    if not db_url or not db_url.startswith("postgresql"):
        print("SKIPPED (DATABASE_URL not set to PostgreSQL; host has no local Postgres)")
        if "--strict" in sys.argv:
            sys.exit(1)
        return

    from pgvector.sqlalchemy import Vector
    from sqlalchemy import Integer, create_engine, select, text
    from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

    class Base(DeclarativeBase):
        pass

    class SpikeVec(Base):
        __tablename__ = "spike_vec"
        id: Mapped[int] = mapped_column(Integer, primary_key=True)
        embedding: Mapped[list[float]] = mapped_column(Vector(768))

    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.drop_all(conn)
        Base.metadata.create_all(conn)
        conn.execute(
            text(
                "CREATE INDEX spike_vec_hnsw_idx ON spike_vec "
                "USING hnsw (embedding vector_cosine_ops)"
            )
        )

    with Session(engine) as session:
        v1 = [1.0] + [0.0] * 767
        v2 = [0.0, 1.0] + [0.0] * 766
        session.add_all([SpikeVec(id=1, embedding=v1), SpikeVec(id=2, embedding=v2)])
        session.commit()

        q = [0.99] + [0.0] * 767
        rows = session.scalars(
            select(SpikeVec).order_by(SpikeVec.embedding.cosine_distance(q)).limit(1)
        ).all()
        assert rows and rows[0].id == 1, f"Unexpected HNSW result: {rows}"

    print("OK")


if __name__ == "__main__":
    main()
