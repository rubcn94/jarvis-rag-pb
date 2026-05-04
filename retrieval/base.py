"""Abstract interface for all vector store backends."""
from abc import ABC, abstractmethod

import numpy as np


class VectorStoreBase(ABC):
    """Common interface shared by FaissStore and QdrantStore."""

    @abstractmethod
    def add(self, embeddings: np.ndarray, chunks: list[dict]) -> None: ...

    @abstractmethod
    def search(
        self,
        query_embedding: np.ndarray,
        k: int = 5,
        threshold: float | None = None,
    ) -> list[tuple[dict, float]]: ...

    @abstractmethod
    def search_hybrid(
        self,
        query_embedding: np.ndarray,
        query_text: str,
        k: int = 5,
        alpha: float = 0.7,
        threshold: float | None = None,
    ) -> list[tuple[dict, float]]: ...

    @abstractmethod
    def save(self) -> None: ...

    @abstractmethod
    def load(self) -> bool: ...

    @abstractmethod
    def clear(self) -> None: ...

    @abstractmethod
    def stats(self) -> dict: ...
