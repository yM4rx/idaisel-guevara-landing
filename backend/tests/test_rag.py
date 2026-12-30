import unicodedata

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app import db
from app.db import Chunk, Document
from app.rag import search_chunks, seed_knowledge_base


def _norm(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()


def test_seed_knowledge_base_is_idempotent(temp_db):
    seed_knowledge_base()
    with db.SessionLocal() as session:
        first_docs = session.scalar(select(func.count(Document.id)))
        first_chunks = session.scalar(select(func.count(Chunk.id)))

    assert first_docs > 0
    assert first_chunks > 0

    seed_knowledge_base()
    with db.SessionLocal() as session:
        second_docs = session.scalar(select(func.count(Document.id)))
        second_chunks = session.scalar(select(func.count(Chunk.id)))
        languages = set(session.scalars(select(Document.language).distinct()).all())

    assert second_docs == first_docs
    assert second_chunks == first_chunks
    assert {"es", "en"} <= languages


def test_search_chunks_returns_relevant_service_in_es_and_en(temp_db):
    seed_knowledge_base()

    es_results = search_chunks("políticas de precios MAP y cumplimiento de marca", "es")
    assert es_results, "expected Spanish chunks for MAP/brand compliance query"
    top_es = _norm(es_results[0])
    assert "map" in top_es
    assert "marca" in top_es or "cumplimiento" in top_es
    assert "icon:" not in es_results[0]
    assert "---" not in es_results[0]

    en_results = search_chunks("brand compliance and MAP pricing policies", "en")
    assert en_results, "expected English chunks for brand compliance query"
    top_en = _norm(en_results[0])
    assert "map" in top_en
    assert "brand" in top_en or "compliance" in top_en
    assert "icon:" not in en_results[0]


def test_sqlite_persistence_works(temp_db):
    seed_knowledge_base()
    with db.SessionLocal() as session:
        expected_docs = session.scalar(select(func.count(Document.id)))
        expected_chunks = session.scalar(select(func.count(Chunk.id)))

    # Open a brand-new engine directly against the SQLite file to prove on-disk persistence.
    fresh_engine = create_engine(temp_db)
    try:
        with Session(fresh_engine) as session:
            assert session.scalar(select(func.count(Document.id))) == expected_docs
            assert session.scalar(select(func.count(Chunk.id))) == expected_chunks

            doc = session.scalars(
                select(Document).where(Document.language == "es")
            ).first()
            assert doc is not None
            assert doc.source_path
            assert doc.title
            assert doc.content
            chunk = session.scalars(
                select(Chunk).where(Chunk.document_id == doc.id)
            ).first()
            assert chunk is not None
            assert chunk.language == "es"
            assert chunk.text
    finally:
        fresh_engine.dispose()
