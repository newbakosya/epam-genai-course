"""Embeddings client: turns text into vectors with a local sentence-transformers model."""
from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


class EmbeddingClient:
    def __init__(self, model_name: str = MODEL_NAME):
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self.dimension = self.model.get_embedding_dimension()

    def embed(self, texts: list[str]) -> list[list[float]]:
        # Normalised vectors: cosine similarity becomes a plain dot product.
        vectors = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return vectors.tolist()


if __name__ == "__main__":
    client = EmbeddingClient()
    a, b, c = client.embed([
        "How do I report a bug clearly?",
        "What should a good defect report contain?",
        "How to round currency amounts in payments?",
    ])

    def dot(x, y):
        return sum(i * j for i, j in zip(x, y))

    print("dimension:", client.dimension)
    print("similar questions:  ", round(dot(a, b), 3))
    print("different questions:", round(dot(a, c), 3))
