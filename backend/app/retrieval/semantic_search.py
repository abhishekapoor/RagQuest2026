import math
import re
import time

from app.config import (
    DEFAULT_TOP_K,
    PER_SOURCE_CANDIDATE_K,
    PER_SOURCE_FINAL_LIMIT,
    RERANK_SCORE_THRESHOLD,
    RRF_K,
    SOURCE_TYPES,
    logger,
)
from app.ingestion.embedding import EmbeddingModel
from app.retrieval.lexical_store import LexicalStore
from app.retrieval.reranker import DocumentReranker
from app.retrieval.vector_store import VectorStore

_ENTITY_ID_RE = re.compile(r"\b[A-Za-z]{2,5}-\d+(?:-\d+)?\b")


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def _chunk_key(doc: dict) -> tuple:
    meta = doc.get("metadata") or {}
    return (
        meta.get("source_type"),
        meta.get("source_file"),
        meta.get("citation"),
        meta.get("chunk_index", 0),
        meta.get("record_id"),
    )


class SemanticSearch:
    """
    Hybrid Multi-Source Search Engine:
    - Per-source metadata-filtered dense vector search (ChromaDB)
    - Per-source BM25 lexical search (SQLite FTS5)
    - Reciprocal Rank Fusion (RRF)
    - CrossEncoder reranking across the combined candidate pool
    - Exact-entity preservation + blended scoring + source-aware deduplication
    """

    def __init__(
        self,
        embedding_model: EmbeddingModel | None = None,
        vector_store: VectorStore | None = None,
        lexical_store: LexicalStore | None = None,
        reranker: DocumentReranker | None = None,
    ):
        self.embedding_model = embedding_model or EmbeddingModel()
        self.vector_store = vector_store or VectorStore()
        self.lexical_store = lexical_store or LexicalStore()
        self.reranker = reranker or DocumentReranker()

        # Keep FTS5 lexical index synchronized via paginated ChromaDB reads
        self.lexical_store.sync_from_vector_store(self.vector_store, batch_size=500)

    def _vector_candidates_for_source(self, query_embedding, source_type: str, k: int) -> list[dict]:
        results = self.vector_store.search(
            query_embedding,
            top_k=k,
            where={"source_type": source_type},
        )
        docs = []
        if not results.get("documents") or not results["documents"][0]:
            return docs

        ids_list = results.get("ids", [[]])[0]
        for i in range(len(results["documents"][0])):
            docs.append({
                "id": ids_list[i] if i < len(ids_list) else None,
                "text": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "distance": float(results["distances"][0][i]),
                "bm25_score": None,
            })
        return docs

    def _lexical_candidates_for_source(self, query: str, source_type: str, k: int) -> list[dict]:
        # For logs, fetch extra and diversify across log files so one verbose log doesn't monopolize slots
        fetch_k = k * 2 if source_type == "log" else k
        hits = self.lexical_store.search(
            query,
            top_k=fetch_k,
            source_types=[source_type],
        )
        if source_type != "log" or len(hits) <= k:
            return hits[:k]

        diversified = []
        by_file: dict[str, list[dict]] = {}
        for h in hits:
            sf = (h.get("metadata") or {}).get("source_file", "")
            by_file.setdefault(sf, []).append(h)

        while len(diversified) < k and any(by_file.values()):
            for sf in list(by_file.keys()):
                if by_file[sf]:
                    diversified.append(by_file[sf].pop(0))
                    if len(diversified) >= k:
                        break
        return diversified

    def _fuse_rrf(self, vector_docs: list[dict], lexical_docs: list[dict], rrf_k: int = RRF_K) -> list[dict]:
        fused: dict[tuple, dict] = {}

        for rank, doc in enumerate(vector_docs, start=1):
            key = _chunk_key(doc)
            entry = fused.setdefault(key, {**doc, "rrf_score": 0.0, "matched_via": []})
            entry["rrf_score"] += 1.0 / (rrf_k + rank)
            if "semantic" not in entry["matched_via"]:
                entry["matched_via"].append("semantic")
            if entry.get("distance") is None and doc.get("distance") is not None:
                entry["distance"] = doc["distance"]

        for rank, doc in enumerate(lexical_docs, start=1):
            key = _chunk_key(doc)
            entry = fused.setdefault(key, {**doc, "rrf_score": 0.0, "matched_via": []})
            entry["rrf_score"] += 1.0 / (rrf_k + rank)
            if "bm25" not in entry["matched_via"]:
                entry["matched_via"].append("bm25")
            if doc.get("bm25_score") is not None:
                entry["bm25_score"] = doc["bm25_score"]

        items = list(fused.values())
        items.sort(key=lambda d: d["rrf_score"], reverse=True)
        return items

    def search_multi_source(
        self,
        query: str,
        source_types: list[str] | None = None,
        top_k: int = 12,
        per_source_k: dict[str, int] | None = None,
        per_source_final_limit: dict[str, int] | None = None,
        rerank_threshold: float | None = None,
        max_rerank_candidates: int = 40,
    ) -> dict:
        """
        Execute multi-source hybrid search (semantic + BM25 + RRF + CrossEncoder reranking).
        Returns detailed retrieval payload including candidate counts and latency.
        """
        t0 = time.perf_counter()
        target_sources = [
            st for st in (source_types or list(SOURCE_TYPES))
            if st in SOURCE_TYPES
        ]
        if not target_sources:
            target_sources = list(SOURCE_TYPES)

        source_k_map = per_source_k or PER_SOURCE_CANDIDATE_K
        final_limit_map = per_source_final_limit or PER_SOURCE_FINAL_LIMIT
        threshold = RERANK_SCORE_THRESHOLD if rerank_threshold is None else rerank_threshold

        query_entities = [m.group(0).upper() for m in _ENTITY_ID_RE.finditer(query)]
        query_embedding = self.embedding_model.generate_embeddings([query])[0]

        candidate_counts: dict[str, int] = {}
        per_source_fused: list[list[dict]] = []

        for st in target_sources:
            k = source_k_map.get(st, 6)
            vec_hits = self._vector_candidates_for_source(query_embedding, st, k=k)
            lex_hits = self._lexical_candidates_for_source(query, st, k=k)
            fused = self._fuse_rrf(vec_hits, lex_hits)
            candidate_counts[st] = len(fused)
            per_source_fused.append(fused)

        # Round-robin merge across sources up to max_rerank_candidates so every source gets evaluated
        combined_pool: list[dict] = []
        seen_keys: set[tuple] = set()
        queues = [list(lst) for lst in per_source_fused]
        while len(combined_pool) < max_rerank_candidates and any(queues):
            for q in queues:
                if not q:
                    continue
                item = q.pop(0)
                key = _chunk_key(item)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                combined_pool.append(item)
                if len(combined_pool) >= max_rerank_candidates:
                    break

        if not combined_pool:
            return {
                "documents": [],
                "sources_searched": target_sources,
                "candidate_counts": candidate_counts,
                "retrieval_ms": round((time.perf_counter() - t0) * 1000, 1),
            }

        reranked = self.reranker.rerank(query, combined_pool, top_k=len(combined_pool))
        max_rrf = max((d.get("rrf_score", 0.0) for d in reranked), default=1.0) or 1.0

        # Apply threshold while preserving exact-entity matches (e.g. tabular IDs penalized by CrossEncoder)
        filtered: list[dict] = []
        for doc in reranked:
            raw_score = doc["rerank_score"]
            text_upper = (doc.get("text") or "").upper()
            meta_citation_upper = str((doc.get("metadata") or {}).get("citation", "")).upper()
            entity_match = bool(
                query_entities
                and any(
                    re.search(rf"\b{re.escape(ent)}\b", text_upper)
                    or re.search(rf"\b{re.escape(ent)}\b", meta_citation_upper)
                    for ent in query_entities
                )
            )
            doc["entity_match"] = entity_match

            if raw_score < threshold and not entity_match:
                continue

            ce_prob = _sigmoid(raw_score)
            norm_rrf = min(1.0, doc.get("rrf_score", 0.0) / max_rrf)
            blended = 0.50 * ce_prob + 0.30 * norm_rrf + (0.20 if entity_match else 0.0)
            doc["relevance_score"] = round(min(1.0, blended), 4)
            filtered.append(doc)

        filtered.sort(key=lambda d: d["relevance_score"], reverse=True)

        # Deduplicate by (source_type, citation, record_id) keeping highest-ranked chunks
        # while enforcing per-source final caps so one source never crowds out others.
        selected: list[dict] = []
        seen_citations: dict[str, int] = {}
        source_selected_counts: dict[str, int] = {}

        for doc in filtered:
            meta = doc.get("metadata") or {}
            st = meta.get("source_type", "document")
            cit = meta.get("citation") or meta.get("record_id") or ""
            dedup_key = f"{st}::{cit}"

            max_chunks_for_cit = 2 if st in ("document", "email_attachment") else 1
            if cit and seen_citations.get(dedup_key, 0) >= max_chunks_for_cit:
                continue

            if source_selected_counts.get(st, 0) >= final_limit_map.get(st, 4):
                continue

            if cit:
                seen_citations[dedup_key] = seen_citations.get(dedup_key, 0) + 1
            source_selected_counts[st] = source_selected_counts.get(st, 0) + 1
            selected.append(doc)

            if len(selected) >= top_k:
                break

        retrieval_ms = round((time.perf_counter() - t0) * 1000, 1)
        logger.info(
            "Multi-source retrieval searched=%s candidates=%s selected=%d in %.1fms",
            target_sources,
            candidate_counts,
            len(selected),
            retrieval_ms,
        )

        return {
            "documents": selected,
            "sources_searched": target_sources,
            "candidate_counts": candidate_counts,
            "retrieval_ms": retrieval_ms,
        }

    def search(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        source_types: list[str] | None = None,
        candidate_k: int = 10,
    ) -> list[dict]:
        """Backward-compatible search method returning ranked document chunks."""
        per_source = {st: candidate_k for st in (source_types or SOURCE_TYPES)}
        result = self.search_multi_source(
            query=query,
            source_types=source_types,
            top_k=top_k,
            per_source_k=per_source,
        )
        return result["documents"]
