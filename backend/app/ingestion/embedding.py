
from sentence_transformers import SentenceTransformer


class EmbeddingModel:

    def __init__(self, model_name="all-MiniLM-L6-v2"):
        print("Loading embedding model...")

        self.model = SentenceTransformer(model_name)

        print("Embedding model loaded!")

    def generate_embeddings(self, texts):
        """
        Convert a list of text chunks into vectors.
        """

        embeddings = self.model.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=True
        )

        return embeddings


if __name__ == "__main__":

    model = EmbeddingModel()

    sample_texts = [
        "MWI cloud infrastructure security standards.",
        "Object storage buckets must enforce encryption.",
        "Creators receive payouts through the platform."
    ]

    embeddings = model.generate_embeddings(sample_texts)

    print("\nEmbedding shape:", embeddings.shape)

    print("\nFirst embedding preview:")
    print(embeddings[0][:10])
