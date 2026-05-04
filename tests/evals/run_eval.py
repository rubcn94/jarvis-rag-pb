"""JARVIS golden-dataset eval runner — Phase 6.

Runs each query in golden_queries.json through the JARVIS API (or directly via
the graph) and measures:
  - keyword recall (how many expected keywords appear in the response)
  - route accuracy (did the graph pick the right route?)
  - latency

Usage (standalone CLI)::

    python tests/evals/run_eval.py [--url http://localhost:8000] [--output results.json]

Usage (programmatic)::

    from tests.evals.run_eval import EvalRunner
    runner = EvalRunner(api_url="http://localhost:8000", api_key="...")
    results = runner.run()
    print(runner.summary(results))
"""
from __future__ import annotations

import argparse
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

_DATASET_PATH = Path(__file__).parent / "golden_queries.json"


@dataclass
class EvalResult:
    id: str
    input: str
    response: str = ""
    expected_keywords: list[str] = field(default_factory=list)
    expected_route: str | None = None
    actual_route: str | None = None
    keyword_recall: float = 0.0
    route_correct: bool | None = None
    latency_ms: float = 0.0
    success: bool = False
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EvalRunner:
    """Run the golden dataset against the JARVIS API.

    Args:
        api_url: Base URL of the running JARVIS FastAPI server.
        api_key: Optional X-API-Key header value.
        timeout: Per-request timeout in seconds.
    """

    def __init__(
        self,
        api_url: str = "http://localhost:8000",
        api_key: str = "",
        timeout: float = 30.0,
    ):
        self._api_url = api_url.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout

    def load_dataset(self) -> list[dict]:
        return json.loads(_DATASET_PATH.read_text(encoding="utf-8"))

    def run(self, limit: int | None = None) -> list[EvalResult]:
        """Run all (or first *limit*) golden queries. Returns list of EvalResult."""
        import httpx

        dataset = self.load_dataset()
        if limit:
            dataset = dataset[:limit]

        headers = {}
        if self._api_key:
            headers["X-API-Key"] = self._api_key

        results = []
        with httpx.Client(timeout=self._timeout) as client:
            for item in dataset:
                result = self._run_one(client, item, headers)
                results.append(result)

        return results

    def _run_one(
        self,
        client,
        item: dict,
        headers: dict,
    ) -> EvalResult:
        result = EvalResult(
            id=item["id"],
            input=item["input"],
            expected_keywords=item.get("expected_keywords", []),
            expected_route=item.get("route"),
        )
        t0 = time.monotonic()
        try:
            resp = client.post(
                f"{self._api_url}/query",
                json={"text": item["input"]},
                headers=headers,
            )
            resp.raise_for_status()
            data = resp.json()
            result.response = data.get("response", "")
            result.actual_route = data.get("route")
            result.latency_ms = (time.monotonic() - t0) * 1000
            result.success = True
            result.keyword_recall = self._keyword_recall(
                result.response, result.expected_keywords
            )
            if result.expected_route:
                result.route_correct = result.actual_route == result.expected_route
        except Exception as exc:
            result.error = str(exc)
            result.latency_ms = (time.monotonic() - t0) * 1000
        return result

    @staticmethod
    def _keyword_recall(response: str, keywords: list[str]) -> float:
        if not keywords:
            return 1.0
        lower = response.lower()
        hits = sum(1 for kw in keywords if kw.lower() in lower)
        return round(hits / len(keywords), 4)

    @staticmethod
    def summary(results: list[EvalResult]) -> dict[str, Any]:
        if not results:
            return {}
        n = len(results)
        successes = [r for r in results if r.success]
        with_keywords = [r for r in successes if r.expected_keywords]
        with_route = [r for r in successes if r.route_correct is not None]

        latencies = sorted(r.latency_ms for r in successes)

        def _pct(lst: list[float], p: float) -> float:
            idx = max(0, int(len(lst) * p) - 1)
            return round(lst[idx], 1)

        return {
            "total": n,
            "success_rate": round(len(successes) / n, 4),
            "keyword_recall_avg": (
                round(sum(r.keyword_recall for r in with_keywords) / len(with_keywords), 4)
                if with_keywords else None
            ),
            "route_accuracy": (
                round(sum(1 for r in with_route if r.route_correct) / len(with_route), 4)
                if with_route else None
            ),
            "latency_p50_ms": _pct(latencies, 0.50) if latencies else None,
            "latency_p95_ms": _pct(latencies, 0.95) if latencies else None,
            "failed": [r.id for r in results if not r.success],
        }


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def _main() -> None:
    parser = argparse.ArgumentParser(description="JARVIS golden-dataset eval runner")
    parser.add_argument("--url", default="http://localhost:8000", help="API base URL")
    parser.add_argument("--key", default="", help="X-API-Key header value")
    parser.add_argument("--output", default="", help="Write JSON results to file")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of queries")
    args = parser.parse_args()

    runner = EvalRunner(api_url=args.url, api_key=args.key)
    results = runner.run(limit=args.limit or None)
    summary = runner.summary(results)

    print("\n=== JARVIS Eval Results ===")
    for k, v in summary.items():
        print(f"  {k}: {v}")

    if args.output:
        data = {
            "summary": summary,
            "results": [r.to_dict() for r in results],
        }
        Path(args.output).write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(f"\nResults written to {args.output}")


if __name__ == "__main__":
    _main()
