"""Mentor knowledge base in the database.

    python -m app.mentor_kb

reads data/KB_Entries.csv, embeds the new or changed entries and stores everything in
knowledge_base_entries and knowledge_base_chunks. Run it once after the migration and again
after every KB change, then restart the API. While serving students, the mentor reads the
knowledge base from the database only.
"""
import hashlib
import json
import logging
import re
import threading
import time

import numpy as np
from sqlalchemy import delete, select

from app.database import make_session_factory
from app.models import KnowledgeBaseChunk, KnowledgeBaseEntry
from app.settings import Settings
from core.rag import KBChunk, KBEntry, RAGService, SentenceTransformerEmbedder, chunk_entry, load_kb

log = logging.getLogger(__name__)
VECTOR_TYPE = "<f4"
RETRY_AFTER_S = 60
WAIT_WHILE_LOADING_S = 10


def model_key(embedder):
    """Same name for the Hub model and its local copy ("BAAI/bge-m3", "...\\models\\bge-m3")."""
    name = getattr(embedder, "model_name", type(embedder).__name__)
    return re.split(r"[\\/]", name.rstrip("\\/"))[-1].lower()


def sync_knowledge_base(session_factory, entries, embedder):
    """Make the tables match `entries`. Returns how many were embedded, unchanged and removed."""
    model = model_key(embedder)
    chunks = {entry.id: chunk_entry(entry) for entry in entries}
    hashes = {
        entry_id: hashlib.sha256(json.dumps(
            [model, [[chunk.kind, chunk.text] for chunk in items]], ensure_ascii=False
        ).encode()).hexdigest()
        for entry_id, items in chunks.items()
    }
    with session_factory() as db:
        stored = dict(db.execute(select(KnowledgeBaseEntry.id, KnowledgeBaseEntry.chunks_hash)).tuples().all())

    changed = [entry.id for entry in entries if stored.get(entry.id) != hashes[entry.id]]
    pending = [chunk for entry_id in changed for chunk in chunks[entry_id]]
    # Embedding takes minutes, so it happens before the transaction that writes the result.
    vectors = RAGService(entries, embedder=embedder)._embed_chunks(pending) if pending else []
    if len(vectors) != len(pending):
        raise ValueError(f"embedder returned {len(vectors)} vectors for {len(pending)} chunks")

    removed = stored.keys() - hashes.keys()
    with session_factory() as db:
        db.execute(delete(KnowledgeBaseChunk).where(KnowledgeBaseChunk.entry_id.in_([*changed, *removed])))
        db.execute(delete(KnowledgeBaseEntry).where(KnowledgeBaseEntry.id.in_(removed)))
        for position, entry in enumerate(entries):
            db.merge(KnowledgeBaseEntry(
                id=entry.id, position=position, title=entry.title, content=entry.text,
                category=entry.category, track=entry.track, questions_en=entry.questions_en,
                title_ar=entry.title_ar, content_ar=entry.text_ar, content_ar_status=entry.text_ar_status,
                source_name=entry.source_name, source_url=entry.source_url,
                embedding_model=model, chunks_hash=hashes[entry.id],
            ))
        db.flush()
        db.add_all(
            KnowledgeBaseChunk(
                entry_id=chunk.entry_id, chunk_index=chunk.chunk_index, kind=chunk.kind, content=chunk.text,
                embedding=np.asarray(vector, dtype=VECTOR_TYPE).tobytes(),
            ) for chunk, vector in zip(pending, vectors)
        )
        db.commit()
    return {"embedded": len(changed), "unchanged": len(entries) - len(changed), "removed": len(removed)}


class StoredRAGService(RAGService):
    """The same search as RAGService, over chunks and vectors that were embedded earlier."""

    def __init__(self, entries, chunks, vectors, embedder):
        super().__init__(entries, embedder=embedder)
        self._stored_chunks, self._stored_vectors = chunks, vectors

    def build_chunks(self):
        return self._stored_chunks

    def _embed_chunks(self, chunks):
        return self._stored_vectors


def load_service(session_factory, embedder):
    with session_factory() as db:
        rows = list(db.scalars(select(KnowledgeBaseEntry).order_by(KnowledgeBaseEntry.position)))
        stored = list(db.scalars(
            select(KnowledgeBaseChunk)
            .join(KnowledgeBaseEntry, KnowledgeBaseEntry.id == KnowledgeBaseChunk.entry_id)
            .order_by(KnowledgeBaseEntry.position, KnowledgeBaseChunk.chunk_index)
        ))
    if not rows:
        raise RuntimeError("the knowledge base tables are empty; run: python -m app.mentor_kb")
    model = model_key(embedder)
    if any(row.embedding_model != model for row in rows):
        raise RuntimeError(f"the stored vectors were not made by {model}; run: python -m app.mentor_kb")
    entries = [KBEntry(
        id=row.id, title=row.title, text=row.content, category=row.category, track=row.track,
        source_name=row.source_name, source_url=row.source_url, title_ar=row.title_ar,
        text_ar=row.content_ar, text_ar_status=row.content_ar_status, questions_en=row.questions_en,
    ) for row in rows]
    chunks = [KBChunk(row.entry_id, row.chunk_index, row.content, row.kind) for row in stored]
    vectors = [np.frombuffer(row.embedding, dtype=VECTOR_TYPE) for row in stored]
    return StoredRAGService(entries, chunks, vectors, embedder)


class DatabaseRetriever:
    """Retriever for MentorEngine. If the knowledge base or the embedding model is not ready,
    it returns no entries: the mentor still answers, from the student's data."""

    def __init__(self, session_factory, embedder=None):
        self.session_factory = session_factory
        self.embedder = embedder or SentenceTransformerEmbedder()
        self._service = None
        self._failed_at = None
        self._lock = threading.Lock()

    def warm_up(self):
        with self._lock:
            return self._load()

    def _load(self):
        if self._service is not None:
            return True
        if self._failed_at is not None and time.monotonic() - self._failed_at < RETRY_AFTER_S:
            return False
        try:
            service = load_service(self.session_factory, self.embedder)
            if not service.warm_up():
                raise RuntimeError("the index could not be built from the stored vectors")
            self.embedder.embed(["warm up"])  # loads the model itself
        except Exception as exc:
            log.warning("mentor knowledge base is not ready: %s", exc)
            self._failed_at = time.monotonic()
            return False
        self._service = service
        return True

    def retrieve(self, question, track=None):
        if self._service is None:
            # A request that arrives while the model is loading does not wait forever.
            if not self._lock.acquire(timeout=WAIT_WHILE_LOADING_S):
                return []
            try:
                if not self._load():
                    return []
            finally:
                self._lock.release()
        return self._service.retrieve(question, track=track)


def main():
    entries = load_kb()
    print(f"Read {len(entries)} entries. The first run embeds all of them and takes a few minutes...")
    session_factory = make_session_factory(Settings.from_env().database_url)
    result = sync_knowledge_base(session_factory, entries, SentenceTransformerEmbedder())
    print("Saved to the database: " + ", ".join(f"{count} {name}" for name, count in result.items()))


if __name__ == "__main__":
    main()
