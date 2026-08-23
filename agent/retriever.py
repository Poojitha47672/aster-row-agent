import os
import numpy as np
from sentence_transformers import SentenceTransformer

from agent.loader import load_knowledge_base, Chunk

MODEL_NAME = "all-MiniLM-L6-v2"

# adjustments applied on top of raw similarity score, based on doc metadata
STATUS_BOOST = {
    "active": 0.05,
    "superseded": -0.15,
    "draft": -0.25,
}
NON_AUTHORITATIVE_PENALTY = -0.5  # policy_authority: none (e.g. internal notes)


class Retriever:
    def __init__(self, kb_path: str):
        self.model = SentenceTransformer(MODEL_NAME)
        self.chunks = load_knowledge_base(kb_path)

        texts = [f"{c.heading}: {c.text}" for c in self.chunks]
        self.embeddings = self.model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)

    def _adjust_score(self, raw_score: float, metadata: dict) -> float:
        score = raw_score
        score += STATUS_BOOST.get(metadata.get("status"), 0)
        if metadata.get("policy_authority") == "none":
            score += NON_AUTHORITATIVE_PENALTY
        return score

    def search(self, query: str, top_k: int = 5) -> list[tuple[Chunk, float]]:
        query_vec = self.model.encode([query], convert_to_numpy=True, normalize_embeddings=True)[0]
        raw_scores = self.embeddings @ query_vec

        adjusted = [self._adjust_score(s, c.metadata) for s, c in zip(raw_scores, self.chunks)]

        top_indices = np.argsort(adjusted)[::-1][:top_k]
        return [(self.chunks[i], float(adjusted[i])) for i in top_indices]


if __name__ == "__main__":
    kb_path = os.path.join(os.path.dirname(__file__), "..", "knowledge-base")
    retriever = Retriever(kb_path)

    query = "how long do I have to return a backpack"
    results = retriever.search(query, top_k=5)

    print(f"Query: {query}\n")
    for chunk, score in results:
        print(f"[{score:.3f}] {chunk.doc_id} :: {chunk.heading} (status={chunk.metadata.get('status')})")