"""Reciprocal Rank Fusion for combining multiple ranked result lists.

RRF score = Σ  1 / (k + rank_i)
where rank_i is the 0-based position in ranking i (0 = best).

Reference: Cormack, Clarke & Buettcher (SIGIR 2009)
"""


def _chunk_key(chunk: dict) -> str:
    """Stable identity key for a chunk dict."""
    # Prefer an explicit id field; fall back to hashing the first 200 chars of content.
    explicit = chunk.get("chunk_id") or chunk.get("id")
    if explicit:
        return str(explicit)
    return str(hash(chunk.get("content", "")[:200]))


def reciprocal_rank_fusion(
    rankings: list[list[tuple[dict, float]]],
    k: int = 60,
    top_k: int = 20,
) -> list[tuple[dict, float]]:
    """Merge ranked lists with RRF.

    Args:
        rankings: Each element is a ranked list of (chunk_dict, score).
        k:        RRF constant — higher values reduce the impact of top ranks.
                  60 is the standard default from the original paper.
        top_k:    How many results to return.

    Returns:
        Merged list of (chunk_dict, rrf_score) sorted by rrf_score descending.
    """
    rrf_scores: dict[str, float] = {}
    key_to_chunk: dict[str, dict] = {}

    for ranking in rankings:
        for rank, (chunk, _) in enumerate(ranking):
            key = _chunk_key(chunk)
            if key not in key_to_chunk:
                key_to_chunk[key] = chunk
            rrf_scores[key] = rrf_scores.get(key, 0.0) + 1.0 / (k + rank + 1)

    sorted_keys = sorted(rrf_scores, key=lambda x: rrf_scores[x], reverse=True)
    return [(key_to_chunk[key], rrf_scores[key]) for key in sorted_keys[:top_k]]
