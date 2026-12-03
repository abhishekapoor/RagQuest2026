from sentence_transformers import CrossEncoder

from app.config import RERANK_MODEL_NAME, logger

_RERANKER_CACHE: dict[str, CrossEncoder] = {}


def _load_cross_encoder(model_name: str) -> CrossEncoder:
    if model_name in _RERANKER_CACHE:
        return _RERANKER_CACHE[model_name]

    try:
        logger.info("Loading reranker model '%s' from local cache...", model_name)
        model = CrossEncoder(model_name, local_files_only=True)
    except Exception:
        logger.info("Local cache miss; downloading reranker model '%s'...", model_name)
        model = CrossEncoder(model_name, local_files_only=False)

    _RERANKER_CACHE[model_name] = model
    logger.info("Reranker model '%s' loaded.", model_name)
    return model


class DocumentReranker:
    def __init__(self, model_name: str | None = None):
        self.model_name = model_name or RERANK_MODEL_NAME
        self.model = _load_cross_encoder(self.model_name)

    def rerank(self, query: str, documents: list[dict], top_k: int | None = None) -> list[dict]:
        if not documents:
            return []

        pairs = [(query, doc["text"]) for doc in documents]
        scores = self.model.predict(pairs)

        ranked_documents = []
        for doc, score in zip(documents, scores):
            result = doc.copy()
            result["rerank_score"] = float(score)
            ranked_documents.append(result)

        ranked_documents.sort(key=lambda x: x["rerank_score"], reverse=True)
        return ranked_documents[:top_k] if top_k is not None else ranked_documents
