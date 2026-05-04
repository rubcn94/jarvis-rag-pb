#!/usr/bin/env python3
"""Migrate an existing FAISS vectorstore to Qdrant.

Usage:
    # With default paths (./vectorstore → localhost:6333)
    python scripts/faiss_to_qdrant.py

    # Custom paths
    python scripts/faiss_to_qdrant.py \\
        --store-dir ./vectorstore \\
        --qdrant-host localhost \\
        --qdrant-port 6333 \\
        --collection jarvis_docs \\
        --batch-size 100

Prerequisites:
    pip install qdrant-client>=1.12.0 faiss-cpu numpy
    docker compose up -d qdrant
"""
import argparse
import logging
import pickle
import sys
from pathlib import Path

import numpy as np

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
logger = logging.getLogger("faiss_to_qdrant")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Migrate FAISS vectorstore to Qdrant")
    p.add_argument("--store-dir",    default="vectorstore", help="FAISS store directory")
    p.add_argument("--qdrant-host",  default="localhost")
    p.add_argument("--qdrant-port",  type=int, default=6333)
    p.add_argument("--collection",   default="jarvis_docs")
    p.add_argument("--batch-size",   type=int, default=100)
    p.add_argument("--dry-run",      action="store_true", help="Validate without uploading")
    return p.parse_args()


def load_faiss_store(store_dir: Path) -> tuple[np.ndarray, list[dict]]:
    """Load FAISS index + metadata from disk."""
    index_path    = store_dir / "faiss.index"
    metadata_path = store_dir / "metadata.pkl"

    if not index_path.exists():
        logger.error(f"FAISS index not found: {index_path}")
        sys.exit(1)
    if not metadata_path.exists():
        logger.error(f"Metadata not found: {metadata_path}")
        sys.exit(1)

    import faiss  # optional dep — only needed for migration
    index = faiss.read_index(str(index_path))
    logger.info(f"FAISS index: {index.ntotal} vectors, dim={index.d}")

    with open(metadata_path, "rb") as f:
        chunks: list[dict] = pickle.load(f)
    logger.info(f"Metadata: {len(chunks)} chunks")

    if index.ntotal != len(chunks):
        logger.warning(
            f"Mismatch: {index.ntotal} vectors vs {len(chunks)} chunks — "
            "will process min(both)"
        )

    # Reconstruct all vectors from the index
    n = min(index.ntotal, len(chunks))
    vectors = np.zeros((n, index.d), dtype=np.float32)
    for i in range(n):
        vectors[i] = index.reconstruct(i)

    return vectors, chunks[:n]


def upload_to_qdrant(
    vectors: np.ndarray,
    chunks: list[dict],
    host: str,
    port: int,
    collection: str,
    batch_size: int,
) -> None:
    import uuid

    from qdrant_client import QdrantClient
    from qdrant_client.models import (
        Distance,
        PointStruct,
        VectorParams,
    )

    client = QdrantClient(host=host, port=port, timeout=30)
    dim = vectors.shape[1]

    # (Re)create collection
    existing = {c.name for c in client.get_collections().collections}
    if collection in existing:
        logger.info(f"Collection '{collection}' exists — appending (use --dry-run to inspect first)")
    else:
        client.create_collection(
            collection_name=collection,
            vectors_config={"dense": VectorParams(size=dim, distance=Distance.COSINE)},
        )
        logger.info(f"Created collection '{collection}' (dim={dim})")

    # Upload in batches
    total = len(chunks)
    uploaded = 0
    for start in range(0, total, batch_size):
        end = min(start + batch_size, total)
        batch_vecs   = vectors[start:end]
        batch_chunks = chunks[start:end]

        points = []
        for vec, chunk in zip(batch_vecs, batch_chunks):
            payload = dict(chunk)
            point_id = payload.get("chunk_id") or str(uuid.uuid4())
            payload["chunk_id"] = point_id
            points.append(PointStruct(
                id=point_id,
                vector={"dense": vec.tolist()},
                payload=payload,
            ))

        client.upsert(collection_name=collection, points=points)
        uploaded += len(points)
        logger.info(f"  Uploaded {uploaded}/{total} chunks")

    logger.info(f"Migration complete: {uploaded} chunks in Qdrant '{collection}'")

    # Verify
    info = client.get_collection(collection)
    logger.info(f"Qdrant reports {info.points_count} points in '{collection}'")


def main() -> None:
    args = parse_args()
    store_dir = Path(args.store_dir)

    logger.info(f"Loading FAISS store from: {store_dir}")
    vectors, chunks = load_faiss_store(store_dir)

    if args.dry_run:
        logger.info(
            f"Dry-run: {len(chunks)} chunks, dim={vectors.shape[1]} — "
            "no data uploaded"
        )
        return

    logger.info(f"Uploading to Qdrant {args.qdrant_host}:{args.qdrant_port}")
    upload_to_qdrant(
        vectors, chunks,
        host=args.qdrant_host,
        port=args.qdrant_port,
        collection=args.collection,
        batch_size=args.batch_size,
    )


if __name__ == "__main__":
    main()
