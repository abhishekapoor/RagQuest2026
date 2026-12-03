from contextlib import closing
import json
import re
import sqlite3
from pathlib import Path

from app.config import FTS_DB_PATH, logger

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "by", "did", "do",
    "does", "for", "from", "had", "has", "have", "how", "in", "into", "is",
    "it", "its", "me", "of", "on", "or", "say", "show", "that", "the",
    "their", "them", "there", "these", "they", "this", "to", "was", "were",
    "what", "when", "where", "which", "who", "why", "will", "with", "all",
    "any", "can", "could", "would", "should", "tell", "give", "find",
}

_ENTITY_TOKEN_RE = re.compile(r"\b[A-Za-z]{2,5}-\d+(?:-\d+)?\b")
_WORD_RE = re.compile(r"[A-Za-z0-9_]+")


class LexicalStore:
    """Disk-backed SQLite FTS5 BM25 index synced via paginated ChromaDB reads."""

    def __init__(self, db_path: Path | str | None = None):
        self.db_path = Path(db_path or FTS_DB_PATH)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_schema(self):
        with closing(self._connect()) as conn, conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS chunks_meta (
                    id TEXT PRIMARY KEY,
                    source_type TEXT NOT NULL,
                    source_file TEXT,
                    citation TEXT,
                    record_id TEXT,
                    text TEXT NOT NULL,
                    metadata_json TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_chunks_meta_source_type
                ON chunks_meta(source_type)
            """)
            conn.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                    chunk_id UNINDEXED,
                    source_type UNINDEXED,
                    text,
                    citation,
                    tokenize='unicode61 remove_diacritics 1'
                )
            """)

    def count(self) -> int:
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM chunks_meta").fetchone()
            return int(row["cnt"]) if row else 0

    def sync_from_vector_store(self, vector_store, batch_size: int = 500) -> int:
        """Build or refresh FTS5 index from ChromaDB using paginated reads."""
        chroma_count = vector_store.count()
        current_count = self.count()

        if chroma_count == 0 or current_count == chroma_count:
            return current_count

        logger.info(
            "Syncing FTS5 lexical index (%d existing -> %d in ChromaDB)...",
            current_count,
            chroma_count,
        )

        with closing(self._connect()) as conn, conn:
            conn.execute("DELETE FROM chunks_fts")
            conn.execute("DELETE FROM chunks_meta")

            synced = 0
            for batch in vector_store.iter_batches(batch_size=batch_size):
                ids = batch["ids"]
                docs = batch["documents"]
                metas = batch["metadatas"]

                meta_rows = []
                fts_rows = []
                for chunk_id, text, meta in zip(ids, docs, metas):
                    meta = meta or {}
                    text = text or ""
                    source_type = str(meta.get("source_type", "document"))
                    source_file = str(meta.get("source_file", ""))
                    citation = str(meta.get("citation", ""))
                    record_id = str(meta.get("record_id", ""))
                    meta_json = json.dumps(meta, ensure_ascii=False)

                    meta_rows.append((
                        chunk_id,
                        source_type,
                        source_file,
                        citation,
                        record_id,
                        text,
                        meta_json,
                    ))
                    fts_rows.append((chunk_id, source_type, text, citation))

                conn.executemany(
                    """
                    INSERT OR REPLACE INTO chunks_meta
                    (id, source_type, source_file, citation, record_id, text, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    meta_rows,
                )
                conn.executemany(
                    """
                    INSERT INTO chunks_fts (chunk_id, source_type, text, citation)
                    VALUES (?, ?, ?, ?)
                    """,
                    fts_rows,
                )
                synced += len(ids)

        logger.info("FTS5 lexical index synced with %d chunks.", synced)
        return synced

    def _build_fts_queries(self, query: str) -> list[str]:
        """
        Build safe FTS5 MATCH expressions.
        Returns a prioritized list: [strict_entity_or_and_query, broad_or_query].
        """
        entities = list(dict.fromkeys(m.group(0) for m in _ENTITY_TOKEN_RE.finditer(query)))
        # Quote hyphenated IDs so FTS5 treats '-' as phrase separator, not NOT
        entity_terms = [f'"{ent}"' for ent in entities]

        cleaned = _ENTITY_TOKEN_RE.sub(" ", query)
        raw_words = _WORD_RE.findall(cleaned.lower())
        words = [
            w for w in dict.fromkeys(raw_words)
            if len(w) >= 2 and w not in _STOPWORDS
        ]
        word_terms = [f'"{w}"' for w in words[:12]]

        queries = []
        if entity_terms and word_terms:
            # Prefer chunks matching exact entities + at least one keyword
            queries.append(f"({' OR '.join(entity_terms)}) AND ({' OR '.join(word_terms)})")
            queries.append(" OR ".join(entity_terms))
        elif entity_terms:
            queries.append(" OR ".join(entity_terms))

        all_terms = entity_terms + word_terms
        if all_terms:
            queries.append(" OR ".join(all_terms))

        return queries

    def search(
        self,
        query: str,
        top_k: int = 10,
        source_types: list[str] | None = None,
    ) -> list[dict]:
        """Run BM25 search via SQLite FTS5, optionally filtered by source_type."""
        fts_queries = self._build_fts_queries(query)
        if not fts_queries:
            return []

        seen_ids = set()
        results = []

        with closing(self._connect()) as conn:
            for fts_expr in fts_queries:
                if len(results) >= top_k:
                    break

                sql = """
                    SELECT
                        m.id,
                        m.text,
                        m.metadata_json,
                        bm25(chunks_fts) AS bm25_score
                    FROM chunks_fts
                    JOIN chunks_meta m ON m.id = chunks_fts.chunk_id
                    WHERE chunks_fts MATCH ?
                """
                params: list = [fts_expr]

                if source_types:
                    placeholders = ", ".join("?" for _ in source_types)
                    sql += f" AND m.source_type IN ({placeholders})"
                    params.extend(source_types)

                sql += " ORDER BY bm25_score ASC LIMIT ?"
                params.append(top_k)

                try:
                    rows = conn.execute(sql, params).fetchall()
                except sqlite3.OperationalError as exc:
                    logger.warning("FTS5 query error for %r: %s", fts_expr, exc)
                    continue

                for row in rows:
                    cid = row["id"]
                    if cid in seen_ids:
                        continue
                    seen_ids.add(cid)
                    results.append({
                        "id": cid,
                        "text": row["text"],
                        "metadata": json.loads(row["metadata_json"]),
                        "bm25_score": float(-row["bm25_score"]),
                        "distance": None,
                    })

        return results[:top_k]
