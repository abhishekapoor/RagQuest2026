from sentence_transformers import SentenceTransformer

from app.config import EMBEDDING_MODEL_NAME, logger

_EMBEDDING_CACHE: dict[str, SentenceTransformer] = {}


def _load_sentence_transformer(model_name: str) -> SentenceTransformer:
    if model_name in _EMBEDDING_CACHE:
        return _EMBEDDING_CACHE[model_name]

    try:
        logger.info("Loading embedding model '%s' from local cache...", model_name)
        model = SentenceTransformer(model_name, local_files_only=True)
    except Exception:
        logger.info("Local cache miss; downloading embedding model '%s'...", model_name)
        model = SentenceTransformer(model_name, local_files_only=False)

    _EMBEDDING_CACHE[model_name] = model
    logger.info("Embedding model '%s' loaded.", model_name)
    return model


class EmbeddingModel:
    def __init__(self, model_name: str | None = None):
        self.model_name = model_name or EMBEDDING_MODEL_NAME
        self.model = _load_sentence_transformer(self.model_name)

    def generate_embeddings(self, texts, batch_size: int = 64, show_progress_bar: bool = False):
        """Convert a list of text chunks into normalized vectors."""
        if not texts:
            return []

        return self.model.encode(
            texts,
            batch_size=batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=show_progress_bar,
        )
