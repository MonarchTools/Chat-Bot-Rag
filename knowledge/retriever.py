"""
Retriever - Semantic search using embeddings and numpy.
"""
import json
import logging
import numpy as np
from pathlib import Path
from typing import List, Dict, Tuple

logger = logging.getLogger("gapgpt.retriever")

class Retriever:
    def __init__(self, vector_db_path: Path, top_k: int = 3, similarity_threshold: float = 0.5):
        self.vector_db_path = vector_db_path
        self.top_k = top_k
        self.similarity_threshold = similarity_threshold
        self.model = None
        self.embeddings = None
        self.chunks = []
        self._load_or_create_index()

    def _load_model(self):
        """Load sentence transformer model."""
        if self.model is None:
            try:
                from sentence_transformers import SentenceTransformer
                # Using multilingual model for Persian support
                self.model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
                logger.info("Loaded sentence transformer model.")
            except Exception as e:
                logger.error(f"Error loading model: {e}")
                raise

    def _load_or_create_index(self):
        """Load existing index or create new one."""
        index_path = self.vector_db_path / "index.npy"
        chunks_path = self.vector_db_path / "chunks.json"

        if index_path.exists() and chunks_path.exists():
            try:
                self.embeddings = np.load(index_path)
                with open(chunks_path, "r", encoding="utf-8") as f:
                    self.chunks = json.load(f)
                logger.info(f"Loaded index with {len(self.chunks)} chunks.")
            except Exception as e:
                logger.error(f"Error loading index: {e}")
                self._create_empty_index()
        else:
            self._create_empty_index()

    def _create_empty_index(self):
        """Create empty index."""
        self._load_model()
        dim = self.model.get_sentence_embedding_dimension()
        self.embeddings = np.array([]).reshape(0, dim)
        self.chunks = []
        self._save_index()

    def _save_index(self):
        """Save index and chunks to disk."""
        self.vector_db_path.mkdir(parents=True, exist_ok=True)
        np.save(self.vector_db_path / "index.npy", self.embeddings)
        with open(self.vector_db_path / "chunks.json", "w", encoding="utf-8") as f:
            json.dump(self.chunks, f, ensure_ascii=False, indent=2)

    def add_chunks(self, chunks: List[Dict]):
        """Add new chunks to the index."""
        if not chunks:
            return
        
        self._load_model()
        
        # Encode chunks
        texts = [chunk["content"] for chunk in chunks]
        new_embeddings = self.model.encode(texts, normalize_embeddings=True)
        
        # Append to existing embeddings
        if self.embeddings.shape[0] == 0:
            self.embeddings = new_embeddings
        else:
            self.embeddings = np.vstack([self.embeddings, new_embeddings])
            
        self.chunks.extend(chunks)
        self._save_index()
        logger.info(f"Added {len(chunks)} chunks to index.")

    def search(self, query: str) -> List[Tuple[Dict, float]]:
        """Search for relevant chunks using Cosine Similarity."""
        if self.embeddings.shape[0] == 0:
            return []
        
        self._load_model()
        
        # Encode query
        query_embedding = self.model.encode([query], normalize_embeddings=True)
        
        # Calculate cosine similarity using numpy dot product
        similarities = np.dot(self.embeddings, query_embedding.T).flatten()
        
        # Get top k indices
        k = min(self.top_k, len(similarities))
        top_indices = np.argsort(similarities)[::-1][:k]
        
        results = []
        for idx in top_indices:
            score = float(similarities[idx])
            if score >= self.similarity_threshold:
                results.append((self.chunks[idx], score))
                
        return results

    def get_context(self, query: str) -> Tuple[str, List[Dict]]:
        """Get formatted context and sources for RAG."""
        results = self.search(query)
        
        if not results:
            return "", []
        
        context_parts = []
        sources = []
        
        for chunk, score in results:
            context_parts.append(chunk["content"])
            sources.append({
                "filename": chunk["metadata"]["filename"],
                "chunk_index": chunk["metadata"]["chunk_index"],
                "score": score
            })
        
        context = "\n\n---\n\n".join(context_parts)
        return context, sources

    def rebuild_index(self, chunks: List[Dict]):
        """Rebuild index from scratch with new chunks."""
        self._load_model()
        self.chunks = chunks
        
        if chunks:
            texts = [chunk["content"] for chunk in chunks]
            self.embeddings = self.model.encode(texts, normalize_embeddings=True)
        else:
            dim = self.model.get_sentence_embedding_dimension()
            self.embeddings = np.array([]).reshape(0, dim)
            
        self._save_index()
        logger.info(f"Rebuilt index with {len(chunks)} chunks.")